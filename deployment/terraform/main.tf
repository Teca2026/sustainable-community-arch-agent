terraform {
  required_version = ">= 1.6.0"

  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 6.0"
    }
  }
}

provider "google" {
  project = var.project_id
  region  = var.region
}

locals {
  required_apis = toset([
    "aiplatform.googleapis.com",
    "artifactregistry.googleapis.com",
    "cloudtrace.googleapis.com",
    "dlp.googleapis.com",
    "logging.googleapis.com",
    "run.googleapis.com",
    "secretmanager.googleapis.com",
  ])
}

resource "google_project_service" "enabled_apis" {
  for_each           = local.required_apis
  project            = var.project_id
  service            = each.value
  disable_on_destroy = false
}

resource "google_artifact_registry_repository" "agent_images" {
  location      = var.region
  repository_id = "${var.service_name}-repo"
  description   = "Container images for Sustainable Community Architecture Agent"
  format        = "DOCKER"

  depends_on = [google_project_service.enabled_apis]
}

resource "google_storage_bucket" "brief_exports" {
  name                        = "${var.project_id}-${var.service_name}-exports"
  location                    = var.region
  uniform_bucket_level_access = true
  force_destroy               = true

  versioning {
    enabled = true
  }

  depends_on = [google_project_service.enabled_apis]
}

resource "google_cloud_run_v2_service" "eco_arch_agent" {
  name     = var.service_name
  location = var.region
  ingress  = "INGRESS_TRAFFIC_ALL"

  template {
    service_account = google_service_account.agent_runtime.email

    scaling {
      min_instance_count = 0
      max_instance_count = var.max_instances
    }

    containers {
      image = var.container_image

      ports {
        container_port = 8080
      }

      env {
        name  = "GCP_PROJECT_ID"
        value = var.project_id
      }
      env {
        name  = "GCP_LOCATION"
        value = var.region
      }
      env {
        name  = "ECO_ARCH_FAST_MODEL"
        value = var.fast_model
      }
      env {
        name  = "ECO_ARCH_REASONING_MODEL"
        value = var.reasoning_model
      }
      env {
        name  = "ECO_ARCH_USE_SECRET_MANAGER"
        value = "true"
      }
      env {
        name  = "ECO_ARCH_USE_CLOUD_DLP"
        value = "true"
      }
      env {
        name  = "ECO_ARCH_OTEL_ENABLED"
        value = "true"
      }
      env {
        name = "GEMINI_API_KEY"
        value_source {
          secret_key_ref {
            secret  = google_secret_manager_secret.gemini_api_key.secret_id
            version = "latest"
          }
        }
      }

      resources {
        limits = {
          cpu    = "2"
          memory = "2Gi"
        }
      }

      liveness_probe {
        http_get {
          path = "/healthz"
        }
      }
    }
  }

  depends_on = [
    google_project_service.enabled_apis,
    google_secret_manager_secret_iam_member.agent_secret_access,
  ]
}
