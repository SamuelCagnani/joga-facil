variable "aws_region" {
  description = "Regiao AWS"
  type        = string
  default     = "us-east-1"
}

variable "project" {
  description = "Nome do projeto"
  type        = string
  default     = "jogafacil"
}

variable "environment" {
  description = "Ambiente"
  type        = string
  default     = "dev"
}

variable "vpc_cidr" {
  description = "CIDR da VPC"
  type        = string
  default     = "10.20.0.0/16"
}

variable "public_subnet_cidrs" {
  description = "CIDRs das subnets publicas"
  type        = list(string)
  default     = ["10.20.1.0/24", "10.20.2.0/24"]
}

variable "ses_emails" {
  description = "E-mails de teste verificados no SES (opcional; producao habilitada)"
  type        = list(string)
  default     = ["samuelcagnani@gmail.com"]
}

variable "alarm_email" {
  description = "E-mail para receber alarmes do CloudWatch"
  type        = string
  default     = "samuelcagnani@gmail.com"
}

variable "image_tag" {
  description = "Tag das imagens no ECR"
  type        = string
  default     = "latest"
}

variable "log_retention_days" {
  description = "Retencao dos logs no CloudWatch"
  type        = number
  default     = 7
}

variable "waf_rate_limit" {
  description = "Limite de requisicoes por IP em 5 minutos"
  type        = number
  default     = 2000
}

variable "api_throttling_rate_limit" {
  description = "Rate limit do stage do API Gateway"
  type        = number
  default     = 100
}

variable "api_throttling_burst_limit" {
  description = "Burst limit do stage do API Gateway"
  type        = number
  default     = 200
}

variable "match_desired_count" {
  description = "Tarefas por replica do match-service (1 em cada uma das 3 replicas = 3 no total)"
  type        = number
  default     = 1
}

variable "domain_name" {
  description = "Dominio apex da plataforma"
  type        = string
  default     = "joga-facil.app.br"
}

variable "www_domain" {
  description = "Dominio www redirecionado para o apex"
  type        = string
  default     = "www.joga-facil.app.br"
}

variable "enable_custom_domain" {
  description = "Ativa ACM, aliases do CloudFront e registros Route53"
  type        = bool
  default     = true
}

variable "google_client_id" {
  description = "Client ID publico do OAuth Google"
  type        = string
  default     = ""
}

variable "google_client_secret" {
  description = "Client Secret do OAuth Google"
  type        = string
  default     = ""
  sensitive   = true
}

variable "budget_monthly_usd" {
  description = "Limite mensal bruto do AWS Budgets, em USD"
  type        = number
  default     = 90
}

variable "credit_remaining_usd" {
  description = "Crédito restante estimado no início do período, em USD"
  type        = number
  default     = 105.28
}

variable "credit_period_start" {
  description = "Início do período do budget de crédito (YYYY-MM-DD_HH:MM)"
  type        = string
  default     = "2026-12-07_00:00"
}

variable "credit_period_end" {
  description = "Fim do período do budget de crédito (YYYY-MM-DD_HH:MM)"
  type        = string
  default     = "2026-12-16_00:00"
}
