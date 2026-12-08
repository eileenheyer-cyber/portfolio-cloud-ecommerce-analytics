# ============================================================
# VARIABLES
# Values in terraform.tfvars (gitignored)
# ============================================================

variable "alert_email" {
  description = "E-mail address for pipeline alerts"
  type        = string
  sensitive   = true # hidden in plan and apply output
}
