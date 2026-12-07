data "aws_caller_identity" "current" {}

data "aws_availability_zones" "available" {
  state = "available"
}

locals {
  name       = "${var.project}-${var.environment}"
  account_id = data.aws_caller_identity.current.account_id
  azs        = slice(data.aws_availability_zones.available.names, 0, length(var.public_subnet_cidrs))
  ses_sender = "no-reply@${var.domain_name}"

  tags = {
    Project     = var.project
    Environment = var.environment
    ManagedBy   = "terraform"
  }

  match_peers = "1@match-1:8002,2@match-2:8002,3@match-3:8002"

  # Definicoes de task do ECS. As imagens sao publicadas no ECR antes do apply.
  task_definitions = {
    user = {
      service_name = "user-service"
      port         = 8005
      image        = "${aws_ecr_repository.service["user-service"].repository_url}:${var.image_tag}"
      environment = [
        { name = "SERVICE_NAME", value = "user-service" },
        { name = "AWS_REGION", value = var.aws_region },
        { name = "DYNAMODB_TABLE", value = "${local.name}-data" },
        { name = "OAUTH_REDIRECT_URI", value = "https://${var.domain_name}/api/auth/google/callback" },
        { name = "FRONTEND_URL", value = "https://${var.domain_name}" },
        { name = "OAUTH_COOKIE_SECURE", value = "true" },
        { name = "SES_SENDER", value = local.ses_sender },
        { name = "SEED_ADMIN_EMAIL", value = "admin@jogafacil.com" },
        { name = "SEED_ADMIN_PASSWORD", value = "admin1234" },
        { name = "SEED_OWNER_EMAIL", value = "owner@jogafacil.com" },
        { name = "SEED_OWNER_PASSWORD", value = "owner1234" },
        { name = "SEED_ORGANIZER_EMAIL", value = "organizer@jogafacil.com" },
        { name = "SEED_ORGANIZER_PASSWORD", value = "organizer1234" },
        { name = "SEED_PLAYER_EMAIL", value = "player@jogafacil.com" },
        { name = "SEED_PLAYER_PASSWORD", value = "player1234" },
      ]
    }

    court = {
      service_name = "court-service"
      port         = 8001
      image        = "${aws_ecr_repository.service["court-service"].repository_url}:${var.image_tag}"
      environment = [
        { name = "SERVICE_NAME", value = "court-service" },
        { name = "AWS_REGION", value = var.aws_region },
        { name = "DYNAMODB_TABLE", value = "${local.name}-data" },
      ]
    }

    match-1 = {
      service_name = "match-service"
      port         = 8002
      image        = "${aws_ecr_repository.service["match-service"].repository_url}:${var.image_tag}"
      environment = [
        { name = "SERVICE_NAME", value = "match-service" },
        { name = "NODE_ID", value = "1" },
        { name = "ADVERTISE_URL", value = "http://match-1:8002" },
        { name = "COURT_SERVICE_URL", value = "http://court-service:8001" },
        { name = "USER_SERVICE_URL", value = "http://user-service:8005" },
        { name = "PEERS", value = local.match_peers },
        { name = "AWS_REGION", value = var.aws_region },
        { name = "DYNAMODB_TABLE", value = "${local.name}-data" },
        { name = "SNS_TOPIC_ARN", value = aws_sns_topic.events.arn },
      ]
    }

    match-2 = {
      service_name = "match-service"
      port         = 8002
      image        = "${aws_ecr_repository.service["match-service"].repository_url}:${var.image_tag}"
      environment = [
        { name = "SERVICE_NAME", value = "match-service" },
        { name = "NODE_ID", value = "2" },
        { name = "ADVERTISE_URL", value = "http://match-2:8002" },
        { name = "COURT_SERVICE_URL", value = "http://court-service:8001" },
        { name = "USER_SERVICE_URL", value = "http://user-service:8005" },
        { name = "PEERS", value = local.match_peers },
        { name = "AWS_REGION", value = var.aws_region },
        { name = "DYNAMODB_TABLE", value = "${local.name}-data" },
        { name = "SNS_TOPIC_ARN", value = aws_sns_topic.events.arn },
      ]
    }

    match-3 = {
      service_name = "match-service"
      port         = 8002
      image        = "${aws_ecr_repository.service["match-service"].repository_url}:${var.image_tag}"
      environment = [
        { name = "SERVICE_NAME", value = "match-service" },
        { name = "NODE_ID", value = "3" },
        { name = "ADVERTISE_URL", value = "http://match-3:8002" },
        { name = "COURT_SERVICE_URL", value = "http://court-service:8001" },
        { name = "USER_SERVICE_URL", value = "http://user-service:8005" },
        { name = "PEERS", value = local.match_peers },
        { name = "AWS_REGION", value = var.aws_region },
        { name = "DYNAMODB_TABLE", value = "${local.name}-data" },
        { name = "SNS_TOPIC_ARN", value = aws_sns_topic.events.arn },
      ]
    }

    notification = {
      service_name = "notification-service"
      port         = 8006
      image        = "${aws_ecr_repository.service["notification-service"].repository_url}:${var.image_tag}"
      environment = [
        { name = "SERVICE_NAME", value = "notification-service" },
        { name = "AWS_REGION", value = var.aws_region },
        { name = "SQS_QUEUE_URL", value = aws_sqs_queue.notifications.id },
        { name = "SES_SENDER", value = local.ses_sender },
        { name = "FRONTEND_URL", value = "https://${var.domain_name}" },
      ]
    }
  }

  # Servicos ECS e o servico Cloud Map usado pelo API Gateway.
  ecs_services = {
    user = {
      task        = "user"
      port        = 8005
      cloudmap    = "user"
      connect_dns = "user-service"
    }
    court = {
      task        = "court"
      port        = 8001
      cloudmap    = "court"
      connect_dns = "court-service"
    }
    match-1 = {
      task        = "match-1"
      port        = 8002
      cloudmap    = "match"
      connect_dns = "match-1"
    }
    match-2 = {
      task        = "match-2"
      port        = 8002
      cloudmap    = "match"
      connect_dns = "match-2"
    }
    match-3 = {
      task        = "match-3"
      port        = 8002
      cloudmap    = "match"
      connect_dns = "match-3"
    }
    notification = {
      task        = "notification"
      port        = 8006
      cloudmap    = null
      connect_dns = null
    }
  }

  cloudmap_services = {
    user  = "user-api"
    court = "court-api"
    match = "match-api"
  }
}
