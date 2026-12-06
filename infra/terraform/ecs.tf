resource "aws_ecs_cluster" "main" {
  name = local.name

  setting {
    name  = "containerInsights"
    value = "disabled"
  }
}

resource "aws_service_discovery_private_dns_namespace" "main" {
  name        = "${var.project}.local"
  description = "Descoberta de servicos do JogaFacil"
  vpc         = aws_vpc.main.id
}

resource "aws_service_discovery_service" "api" {
  for_each = local.cloudmap_services

  name = each.value

  dns_config {
    namespace_id   = aws_service_discovery_private_dns_namespace.main.id
    routing_policy = "MULTIVALUE"

    dns_records {
      ttl  = 10
      type = "SRV"
    }
  }
}

resource "aws_cloudwatch_log_group" "service" {
  for_each = local.task_definitions

  name              = "/ecs/${local.name}/${each.key}"
  retention_in_days = var.log_retention_days
}

resource "aws_ecs_task_definition" "service" {
  for_each = local.task_definitions

  family                   = "${local.name}-${each.key}"
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = "256"
  memory                   = "512"
  execution_role_arn       = aws_iam_role.execution.arn
  task_role_arn            = aws_iam_role.task.arn

  container_definitions = jsonencode([
    {
      name      = each.value.service_name
      image     = each.value.image
      essential = true

      portMappings = [
        {
          name          = "http"
          containerPort = each.value.port
          hostPort      = each.value.port
          protocol      = "tcp"
          appProtocol   = "http"
        }
      ]

      environment = each.value.environment

      secrets = concat(
        [
          { name = "JWT_SECRET", valueFrom = aws_secretsmanager_secret.jwt.arn },
          { name = "INTERNAL_TOKEN", valueFrom = aws_secretsmanager_secret.internal.arn },
        ],
        each.key == "user" ? [
          { name = "GOOGLE_CLIENT_ID", valueFrom = "${aws_secretsmanager_secret.google_oauth.arn}:client_id::" },
          { name = "GOOGLE_CLIENT_SECRET", valueFrom = "${aws_secretsmanager_secret.google_oauth.arn}:client_secret::" },
        ] : []
      )

      logConfiguration = {
        logDriver = "awslogs"
        options = {
          "awslogs-group"         = aws_cloudwatch_log_group.service[each.key].name
          "awslogs-region"        = var.aws_region
          "awslogs-stream-prefix" = "ecs"
        }
      }

      healthCheck = {
        command = [
          "CMD-SHELL",
          "python -c \"import urllib.request; urllib.request.urlopen('http://127.0.0.1:${each.value.port}/health')\" || exit 1",
        ]
        interval    = 30
        timeout     = 5
        retries     = 3
        startPeriod = 30
      }
    }
  ])

  depends_on = [
    aws_secretsmanager_secret_version.jwt,
    aws_secretsmanager_secret_version.internal,
    aws_secretsmanager_secret_version.google_oauth,
  ]
}

resource "aws_ecs_service" "service" {
  for_each = local.ecs_services

  name             = "${local.name}-${each.key}"
  cluster          = aws_ecs_cluster.main.id
  task_definition  = aws_ecs_task_definition.service[each.value.task].arn
  launch_type      = "FARGATE"
  platform_version = "LATEST"
  desired_count    = can(regex("^match", each.key)) ? var.match_desired_count : 1

  deployment_circuit_breaker {
    enable   = true
    rollback = true
  }

  network_configuration {
    subnets          = aws_subnet.public[*].id
    security_groups  = [aws_security_group.tasks.id]
    assign_public_ip = true
  }

  dynamic "service_registries" {
    for_each = each.value.cloudmap == null ? [] : [1]

    content {
      registry_arn = aws_service_discovery_service.api[each.value.cloudmap].arn
      port         = each.value.port
    }
  }

  dynamic "service_connect_configuration" {
    for_each = each.value.cloudmap == null ? [] : [1]

    content {
      enabled   = true
      namespace = aws_service_discovery_private_dns_namespace.main.arn

      service {
        port_name      = "http"
        discovery_name = each.value.connect_dns

        client_alias {
          port     = each.value.port
          dns_name = each.value.connect_dns
        }
      }
    }
  }

  depends_on = [
    aws_iam_role_policy.task,
    aws_service_discovery_service.api,
  ]
}
