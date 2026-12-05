resource "aws_apigatewayv2_api" "main" {
  name          = "${local.name}-api"
  protocol_type = "HTTP"

  cors_configuration {
    allow_origins = ["*"]
    allow_methods = ["*"]
    allow_headers = ["authorization", "content-type", "idempotency-key"]
    max_age       = 300
  }
}

resource "aws_apigatewayv2_vpc_link" "main" {
  name               = "${local.name}-vpclink"
  subnet_ids         = aws_subnet.public[*].id
  security_group_ids = [aws_security_group.vpclink.id]
}

resource "aws_apigatewayv2_integration" "service" {
  for_each = local.cloudmap_services

  api_id                 = aws_apigatewayv2_api.main.id
  integration_type       = "HTTP_PROXY"
  integration_method     = "ANY"
  integration_uri        = aws_service_discovery_service.api[each.key].arn
  connection_type        = "VPC_LINK"
  connection_id          = aws_apigatewayv2_vpc_link.main.id
  payload_format_version = "1.0"
  timeout_milliseconds   = 29000
}

resource "aws_apigatewayv2_integration" "health" {
  for_each = local.cloudmap_services

  api_id                 = aws_apigatewayv2_api.main.id
  integration_type       = "HTTP_PROXY"
  integration_method     = "GET"
  integration_uri        = aws_service_discovery_service.api[each.key].arn
  connection_type        = "VPC_LINK"
  connection_id          = aws_apigatewayv2_vpc_link.main.id
  payload_format_version = "1.0"
  timeout_milliseconds   = 29000

  request_parameters = {
    "overwrite:path" = "/health"
  }
}

locals {
  api_routes = {
    "ANY /auth"                    = { integration = "user", health = false }
    "ANY /auth/{proxy+}"           = { integration = "user", health = false }
    "ANY /users"                   = { integration = "user", health = false }
    "ANY /users/{proxy+}"          = { integration = "user", health = false }
    "ANY /establishments"          = { integration = "court", health = false }
    "ANY /establishments/{proxy+}" = { integration = "court", health = false }
    "ANY /courts"                  = { integration = "court", health = false }
    "ANY /courts/{proxy+}"         = { integration = "court", health = false }
    "ANY /matches"                 = { integration = "match", health = false }
    "ANY /matches/{proxy+}"        = { integration = "match", health = false }
    "ANY /cluster"                 = { integration = "match", health = false }
    "ANY /cluster/{proxy+}"        = { integration = "match", health = false }
    "ANY /naming"                  = { integration = "match", health = false }
    "GET /health/user"             = { integration = "user", health = true }
    "GET /health/court"            = { integration = "court", health = true }
    "GET /health/match"            = { integration = "match", health = true }
  }
}

resource "aws_apigatewayv2_route" "main" {
  for_each = local.api_routes

  api_id    = aws_apigatewayv2_api.main.id
  route_key = each.key

  target = each.value.health ? (
    "integrations/${aws_apigatewayv2_integration.health[each.value.integration].id}"
    ) : (
    "integrations/${aws_apigatewayv2_integration.service[each.value.integration].id}"
  )
}

resource "aws_apigatewayv2_stage" "default" {
  api_id      = aws_apigatewayv2_api.main.id
  name        = "$default"
  auto_deploy = true

  default_route_settings {
    throttling_rate_limit  = var.api_throttling_rate_limit
    throttling_burst_limit = var.api_throttling_burst_limit
  }
}
