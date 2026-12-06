resource "random_password" "jwt" {
  length  = 48
  special = false
}

resource "random_password" "internal" {
  length  = 32
  special = false
}

resource "aws_secretsmanager_secret" "jwt" {
  name                    = "${local.name}/jwt_secret"
  recovery_window_in_days = 0
}

resource "aws_secretsmanager_secret_version" "jwt" {
  secret_id     = aws_secretsmanager_secret.jwt.id
  secret_string = random_password.jwt.result
}

resource "aws_secretsmanager_secret" "internal" {
  name                    = "${local.name}/internal_token"
  recovery_window_in_days = 0
}

resource "aws_secretsmanager_secret_version" "internal" {
  secret_id     = aws_secretsmanager_secret.internal.id
  secret_string = random_password.internal.result
}

resource "aws_secretsmanager_secret" "google_oauth" {
  name                    = "${local.name}/google_oauth"
  recovery_window_in_days = 0
}

resource "aws_secretsmanager_secret_version" "google_oauth" {
  secret_id = aws_secretsmanager_secret.google_oauth.id
  secret_string = jsonencode({
    client_id     = var.google_client_id
    client_secret = var.google_client_secret
  })
}
