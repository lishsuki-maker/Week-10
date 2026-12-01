variable "vpc_cidr" {
  type    = string
  default = "10.0.0.0/16"
}

variable "image_tag" {
  type = string
}

variable "on_call_email" {
  type    = string
  default = "lish.edrina@hotmail.com"
}

variable "model_id" {
  type        = string
  default     = "au.anthropic.claude-haiku-4-5-20251001-v1:0"
}
