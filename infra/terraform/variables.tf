variable "aws_region" {
  type    = string
  default = "us-east-1"
}

variable "project_name" {
  type    = string
  default = "mcp-control-plane"
}

variable "environment" {
  type    = string
  default = "prod"
}

variable "gateway_image" {
  type = string
}

variable "dashboard_image" {
  type = string
}

variable "db_password" {
  type      = string
  sensitive = true
}

variable "admin_token" {
  type      = string
  sensitive = true
}

variable "admin_bearer_token" {
  type      = string
  sensitive = true
  default   = ""
}

variable "api_key_pepper" {
  type      = string
  sensitive = true
}

variable "allowed_origins" {
  type    = string
  default = "http://localhost:3000"
}

variable "public_base_url" {
  type = string
}

variable "certificate_arn" {
  type        = string
  description = "ACM certificate ARN for the public HTTPS listener"
}

variable "alert_email" {
  type    = string
  default = ""
}

variable "oidc_issuer" {
  type    = string
  default = ""
}

variable "oidc_audience" {
  type    = string
  default = ""
}

variable "oidc_jwks_url" {
  type    = string
  default = ""
}

variable "allow_admin_token_fallback" {
  type    = bool
  default = false
}

variable "token_price_per_million" {
  type    = number
  default = 0
}

variable "alert_webhook_url" {
  type    = string
  default = ""
}

variable "desired_count" {
  type    = number
  default = 1
}
