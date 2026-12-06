output "api_url" {
  description = "URL base do API Gateway"
  value       = aws_apigatewayv2_api.main.api_endpoint
}

output "cloudfront_url" {
  description = "URL publica do frontend"
  value       = "https://${aws_cloudfront_distribution.frontend.domain_name}"
}

output "frontend_bucket" {
  description = "Bucket S3 do frontend"
  value       = aws_s3_bucket.frontend.bucket
}

output "cloudfront_distribution_id" {
  description = "ID da distribuicao CloudFront"
  value       = aws_cloudfront_distribution.frontend.id
}

output "ecr_repositories" {
  description = "URLs dos repositorios ECR por servico"
  value       = { for key, repo in aws_ecr_repository.service : key => repo.repository_url }
}

output "dynamodb_table" {
  description = "Nome da tabela DynamoDB"
  value       = aws_dynamodb_table.main.name
}

output "sns_events_topic_arn" {
  description = "ARN do topico de eventos"
  value       = aws_sns_topic.events.arn
}

output "sqs_notifications_url" {
  description = "URL da fila de notificacoes"
  value       = aws_sqs_queue.notifications.id
}

output "ecs_cluster_name" {
  description = "Nome do cluster ECS"
  value       = aws_ecs_cluster.main.name
}

output "vpc_id" {
  description = "ID da VPC"
  value       = aws_vpc.main.id
}

output "public_subnet_ids" {
  description = "IDs das subnets publicas"
  value       = aws_subnet.public[*].id
}

output "ses_identities" {
  description = "E-mails que precisam ser verificados no SES"
  value       = [for identity in aws_ses_email_identity.emails : identity.email]
}
