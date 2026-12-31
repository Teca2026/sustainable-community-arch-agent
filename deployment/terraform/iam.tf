# Dedicated least-privilege service account for the Cloud Run agent runtime.
resource "google_service_account" "agent_runtime" {
  account_id   = "eco-arch-agent-sa"
  display_name = "Sustainable Community Architecture Agent Runtime SA"
  project      = var.project_id

  depends_on = [google_project_service.enabled_apis]
}

locals {
  runtime_iam_roles = toset([
    "roles/aiplatform.user",
    "roles/cloudtrace.agent",
    "roles/dlp.user",
    "roles/logging.logWriter",
  ])
}

resource "google_project_iam_member" "agent_runtime_roles" {
  for_each = local.runtime_iam_roles
  project  = var.project_id
  role     = each.value
  member   = "serviceAccount:${google_service_account.agent_runtime.email}"
}

resource "google_storage_bucket_iam_member" "brief_exports_writer" {
  bucket = google_storage_bucket.brief_exports.name
  role   = "roles/storage.objectAdmin"
  member = "serviceAccount:${google_service_account.agent_runtime.email}"
}
