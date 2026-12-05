terraform {
  required_version = ">= 1.6.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
    random = {
      source  = "hashicorp/random"
      version = "~> 3.6"
    }
  }

  # Estado local por enquanto. Para producao, migrar para backend S3 + lock DynamoDB.
}

provider "aws" {
  region = var.aws_region

  default_tags {
    tags = local.tags
  }
}
