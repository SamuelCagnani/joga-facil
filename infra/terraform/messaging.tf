resource "aws_sns_topic" "events" {
  name = "${local.name}-events"
}

resource "aws_sqs_queue" "notifications_dlq" {
  name                      = "${local.name}-notifications-dlq"
  message_retention_seconds = 1209600
  sqs_managed_sse_enabled   = true
}

resource "aws_sqs_queue" "notifications" {
  name                       = "${local.name}-notifications"
  visibility_timeout_seconds = 60
  message_retention_seconds  = 345600
  sqs_managed_sse_enabled    = true

  redrive_policy = jsonencode({
    deadLetterTargetArn = aws_sqs_queue.notifications_dlq.arn
    maxReceiveCount     = 5
  })
}

resource "aws_sqs_queue" "audit" {
  name                      = "${local.name}-audit"
  message_retention_seconds = 345600
  sqs_managed_sse_enabled   = true
}

locals {
  event_queues = {
    notifications = aws_sqs_queue.notifications
    audit         = aws_sqs_queue.audit
  }
}

data "aws_iam_policy_document" "queue_policy" {
  for_each = local.event_queues

  statement {
    effect = "Allow"

    principals {
      type        = "Service"
      identifiers = ["sns.amazonaws.com"]
    }

    actions   = ["sqs:SendMessage"]
    resources = [each.value.arn]

    condition {
      test     = "ArnEquals"
      variable = "aws:SourceArn"
      values   = [aws_sns_topic.events.arn]
    }
  }
}

resource "aws_sqs_queue_policy" "event_queue" {
  for_each = local.event_queues

  queue_url = each.value.id
  policy    = data.aws_iam_policy_document.queue_policy[each.key].json
}

resource "aws_sns_topic_subscription" "event_queue" {
  for_each = local.event_queues

  topic_arn            = aws_sns_topic.events.arn
  protocol             = "sqs"
  endpoint             = each.value.arn
  raw_message_delivery = true
}

resource "aws_sns_topic" "alarms" {
  name = "${local.name}-alarms"
}

resource "aws_sns_topic_subscription" "alarms_email" {
  topic_arn = aws_sns_topic.alarms.arn
  protocol  = "email"
  endpoint  = var.alarm_email
}
