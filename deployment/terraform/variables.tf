variable "project_id" {
  description = "Google Cloud project ID for deploying the Sustainable Community Architecture Agent."
  type        = string
}

variable "region" {
  description = "Google Cloud region for Cloud Run, Artifact Registry, and Secret Manager."
  type        = string
  default     = "us-central1"
}

variable "service_name" {
  description = "Name of the Cloud Run service and associated resources."
  type        = string
  default     = "sustainable-community-arch-agent"
}

variable "container_image" {
  description = "Fully qualified container image URI in Artifact Registry."
  type        = string
}

variable "fast_model" {
  description = "Fast-tier Gemini model used for lookups, spatial math, and context compaction."
  type        = string
  default     = "gemini-3.5-flash-lite"
}

variable "reasoning_model" {
  description = "Reasoning-tier Gemini model used for trade-off optimization and critic self-eval."
  type        = string
  default     = "gemini-3.8-flash"
}

variable "max_instances" {
  description = "Maximum Cloud Run auto-scaling instances."
  type        = number
  default     = 5
}
