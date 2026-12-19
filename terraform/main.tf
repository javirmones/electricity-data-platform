# Airflow and Postgres on a local Kubernetes cluster (kind).
terraform {
  required_version = ">= 1.6"
  required_providers {
    kubernetes = { source = "hashicorp/kubernetes", version = "~> 2.35" }
    helm       = { source = "hashicorp/helm", version = "~> 2.17" }
    random     = { source = "hashicorp/random", version = "~> 3.6" }
  }
}

provider "kubernetes" {
  config_path    = var.kubeconfig
  config_context = var.kube_context
}

provider "helm" {
  kubernetes {
    config_path    = var.kubeconfig
    config_context = var.kube_context
  }
}

resource "kubernetes_namespace" "data" {
  metadata { name = "data-platform" }
}

resource "random_password" "postgres" {
  length  = 24
  special = false
}

resource "random_password" "fernet" {
  length  = 32
  special = false
}

resource "random_password" "jwt" {
  length  = 48
  special = false
}

resource "kubernetes_secret" "postgres" {
  metadata {
    name      = "postgres"
    namespace = kubernetes_namespace.data.metadata[0].name
  }
  data = { password = random_password.postgres.result }
}

resource "kubernetes_secret" "pipeline" {
  metadata {
    name      = "pipeline-env"
    namespace = kubernetes_namespace.data.metadata[0].name
  }
  data = {
    PGHOST            = "postgres"
    PGUSER            = "airflow"
    PGPASSWORD        = random_password.postgres.result
    PGDATABASE        = "airflow"
    ALERT_WEBHOOK_URL = var.alert_webhook_url
  }
}

# One Postgres holds both Airflow metadata (public schema) and the warehouse
# schemas (raw, analytics, monitoring). Enough for a demo, not for production.
resource "kubernetes_stateful_set" "postgres" {
  metadata {
    name      = "postgres"
    namespace = kubernetes_namespace.data.metadata[0].name
  }
  spec {
    service_name = "postgres"
    replicas     = 1
    selector { match_labels = { app = "postgres" } }
    template {
      metadata { labels = { app = "postgres" } }
      spec {
        container {
          name  = "postgres"
          image = "postgres:16"
          port { container_port = 5432 }
          env {
            name  = "POSTGRES_USER"
            value = "airflow"
          }
          env {
            name = "POSTGRES_PASSWORD"
            value_from {
              secret_key_ref {
                name = kubernetes_secret.postgres.metadata[0].name
                key  = "password"
              }
            }
          }
          env {
            name  = "PGDATA"
            value = "/var/lib/postgresql/data/pgdata"
          }
          volume_mount {
            name       = "data"
            mount_path = "/var/lib/postgresql/data"
          }
          readiness_probe {
            exec { command = ["pg_isready", "-U", "airflow"] }
          }
        }
      }
    }
    volume_claim_template {
      metadata { name = "data" }
      spec {
        access_modes = ["ReadWriteOnce"]
        resources { requests = { storage = "2Gi" } }
      }
    }
  }
}

resource "kubernetes_service" "postgres" {
  metadata {
    name      = "postgres"
    namespace = kubernetes_namespace.data.metadata[0].name
  }
  spec {
    selector = { app = "postgres" }
    port { port = 5432 }
  }
}

resource "helm_release" "airflow" {
  name       = "airflow"
  repository = "https://airflow.apache.org"
  chart      = "airflow"
  version    = "1.18.0"
  namespace  = kubernetes_namespace.data.metadata[0].name
  timeout    = 900

  values = [yamlencode({
    defaultAirflowRepository = var.image_repository
    defaultAirflowTag        = var.image_tag
    airflowVersion           = "3.0.6"
    executor                 = "LocalExecutor"

    postgresql = { enabled = false }
    data = {
      metadataConnection = {
        user = "airflow"
        pass = random_password.postgres.result
        host = "postgres"
        port = 5432
        db   = "airflow"
      }
    }
    fernetKey = base64encode(random_password.fernet.result)
    jwtSecret = random_password.jwt.result

    extraEnvFrom = "- secretRef:\n    name: ${kubernetes_secret.pipeline.metadata[0].name}\n"

    # Required when installing with Terraform, otherwise the release waits forever.
    createUserJob      = { useHelmHooks = false, applyCustomEnv = false }
    migrateDatabaseJob = { useHelmHooks = false, applyCustomEnv = false }

    triggerer = { enabled = false }
    statsd    = { enabled = false }
  })]

  depends_on = [kubernetes_stateful_set.postgres, kubernetes_service.postgres]
}
