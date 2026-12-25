<?php
/**
 * LUANDLA: read-only endpoint with the MailPoet newsletter totals (D134).
 *
 * GET /wp-json/wc-luandla/v1/email-stats
 *
 * Returns one entry per sent newsletter: id, campaign, send_date, sent, tracked,
 * opened, clicked. tracked = recipients whose email could be measured (sent with tracking).
 * Totals only: no subject, no names, no email addresses (BR-PRV-01).
 *
 * Login: WooCommerce API key (read permission is enough). WooCommerce accepts its keys
 * for every route whose namespace starts with "wc-", so no extra password is needed.
 *
 * Counts like MailPoet's own statistics page: unique subscribers, clicks without bots.
 * It reads MailPoet's internal tables; if an update changes them, the endpoint answers
 * with an error and the Azure function keeps the last good file.
 *
 * WPCode: type "PHP Snippet", location "Run Everywhere". Paste without the first line (<?php).
 */

add_action( 'rest_api_init', function () {
	register_rest_route( 'wc-luandla/v1', '/email-stats', array(
		'methods'             => 'GET',
		'callback'            => 'luandla_email_stats',
		'permission_callback' => function () {
			return current_user_can( 'view_woocommerce_reports' );
		},
	) );
} );

if ( ! function_exists( 'luandla_email_stats' ) ) {
	function luandla_email_stats() {
		global $wpdb;
		$p = $wpdb->prefix . 'mailpoet_';

		// MailPoet setting: are automatic opens (e.g. Apple Mail) counted separately?
		$opens_filter = '';
		if ( class_exists( '\MailPoet\Settings\SettingsController' ) ) {
			$opens = \MailPoet\Settings\SettingsController::getInstance()->get( 'tracking.opens', 'merged' );
			if ( 'separated' === $opens ) {
				$opens_filter = 'WHERE user_agent_type = 0';
			}
		}

		// One row per sent newsletter (no welcome mails, no automations)
		$newsletters = $wpdb->get_results(
			"SELECT n.id, n.ga_campaign, DATE(n.sent_at) AS send_date,
			        COALESCE(q.sent, 0) AS sent,
			        COALESCE(q.sent, 0) - COALESCE(u.not_tracked, 0) AS tracked,
			        COALESCE(o.opened, 0) AS opened,
			        COALESCE(c.clicked, 0) AS clicked
			FROM {$p}newsletters n
			LEFT JOIN (
				SELECT sq.newsletter_id, SUM(sq.count_processed) AS sent
				FROM {$p}sending_queues sq
				JOIN {$p}scheduled_tasks t ON t.id = sq.task_id
				WHERE t.status = 'completed'
				GROUP BY sq.newsletter_id
			) q ON q.newsletter_id = n.id
			LEFT JOIN (
				SELECT sn.newsletter_id, COUNT(sn.id) AS not_tracked
				FROM {$p}statistics_newsletters sn
				JOIN {$p}sending_queues sq ON sq.id = sn.queue_id
				JOIN {$p}scheduled_tasks t ON t.id = sq.task_id
				WHERE sn.sent_with_tracking = 0 AND t.status = 'completed'
				GROUP BY sn.newsletter_id
			) u ON u.newsletter_id = n.id
			LEFT JOIN (
				SELECT newsletter_id, COUNT(DISTINCT subscriber_id) AS opened
				FROM {$p}statistics_opens {$opens_filter}
				GROUP BY newsletter_id
			) o ON o.newsletter_id = n.id
			LEFT JOIN (
				SELECT newsletter_id, COUNT(DISTINCT subscriber_id) AS clicked
				FROM {$p}statistics_clicks
				WHERE user_agent_type = 0
				GROUP BY newsletter_id
			) c ON c.newsletter_id = n.id
			WHERE n.type = 'standard' AND n.status = 'sent' AND n.sent_at IS NOT NULL
			ORDER BY n.sent_at"
		);
		if ( $wpdb->last_error ) {
			return new WP_Error( 'luandla_email_stats', 'MailPoet tables could not be read', array( 'status' => 500 ) );
		}

		// Links of the newsletters, to find the utm_campaign slug
		$links = $wpdb->get_results(
			"SELECT DISTINCT newsletter_id, url
			FROM {$p}newsletter_links
			WHERE url LIKE '%utm_campaign=%'"
		);
		if ( $wpdb->last_error ) {
			return new WP_Error( 'luandla_email_stats', 'MailPoet links could not be read', array( 'status' => 500 ) );
		}

		// How often each slug appears per newsletter
		$slugs = array();
		foreach ( $links as $link ) {
			$query = wp_parse_url( str_replace( '&amp;', '&', $link->url ), PHP_URL_QUERY );
			wp_parse_str( (string) $query, $params );
			$slug = isset( $params['utm_campaign'] ) && is_string( $params['utm_campaign'] ) ? trim( $params['utm_campaign'] ) : '';
			if ( '' !== $slug ) {
				$count = isset( $slugs[ $link->newsletter_id ][ $slug ] ) ? $slugs[ $link->newsletter_id ][ $slug ] : 0;
				$slugs[ $link->newsletter_id ][ $slug ] = $count + 1;
			}
		}

		$rows = array();
		foreach ( $newsletters as $n ) {
			// Most used slug in the links, otherwise MailPoet's own campaign field, otherwise null
			$campaign = trim( (string) $n->ga_campaign );
			if ( ! empty( $slugs[ $n->id ] ) ) {
				arsort( $slugs[ $n->id ] );
				$campaign = (string) key( $slugs[ $n->id ] );
			}
			$rows[] = array(
				'id'        => (int) $n->id,
				'campaign'  => '' === $campaign ? null : $campaign,
				'send_date' => $n->send_date,
				'sent'      => (int) $n->sent,
				'tracked'   => (int) $n->tracked,
				'opened'    => (int) $n->opened,
				'clicked'   => (int) $n->clicked,
			);
		}

		$response = new WP_REST_Response( $rows );
		$response->header( 'Cache-Control', 'no-store' );
		return $response;
	}
}
