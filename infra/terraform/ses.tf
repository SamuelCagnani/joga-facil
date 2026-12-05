resource "aws_ses_email_identity" "emails" {
  for_each = toset(var.ses_emails)

  email = each.value
}
