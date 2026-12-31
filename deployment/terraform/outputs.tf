output "cloud_run_service_url" {
  description = "HTTPS endpoint of the deployed Sustainable Community Architecture Agent."
  value       = google_cloud_run_v2_service.eco_arch_agent.uri
}

output "runtime_service_account_email" {
  description = "Least-privilege service account attached to the Cloud Run service."
  value       = google_service_account.agent_runtime.email
}

output "artifact_registry_repository" {
  description = "Artifact Registry Docker repository path."
  value       = "${var.region}-docker.pkg.dev/${var.project_id}/${google_artifact_registry_repository.agent_images.repository_id}"
}

output "gemini_api_key_secret_id" {
  description = "Secret Manager secret ID for uploading the Gemini API key version."
  value       = google_secret_manager_secret.gemini_api_key.secret_id
}
