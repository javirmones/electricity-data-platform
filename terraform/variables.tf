variable "kubeconfig" {
  type    = string
  default = "~/.kube/config"
}

variable "kube_context" {
  type    = string
  default = "kind-electricity"
}

variable "image_repository" {
  type    = string
  default = "electricity-airflow"
}

variable "image_tag" {
  type    = string
  default = "local"
}

variable "alert_webhook_url" {
  description = "Slack or MS Teams incoming webhook. Empty means alerts are only logged."
  type        = string
  default     = ""
  sensitive   = true
}
