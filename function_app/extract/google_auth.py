# ============================================================
# GOOGLE LOGIN HELPER
# Creates the login (credentials) for the Google service account.
# Used by the GA4 and Search Console scripts.
# ============================================================

import json
import os

from google.oauth2 import service_account


def get_credentials(scopes):
    # Return the service account credentials for the given scopes.
    #   In Azure:  the key content comes from Key Vault as GOOGLE_KEY_JSON
    #   Locally:   the key file path comes from the .env file as GOOGLE_KEY_FILE

    key_json = os.getenv("GOOGLE_KEY_JSON")

    if key_json:
        # Key as text → Python dictionary → credentials
        key_info = json.loads(key_json)
        return service_account.Credentials.from_service_account_info(key_info, scopes=scopes)

    # Key as file
    key_file = os.environ["GOOGLE_KEY_FILE"]
    return service_account.Credentials.from_service_account_file(key_file, scopes=scopes)
