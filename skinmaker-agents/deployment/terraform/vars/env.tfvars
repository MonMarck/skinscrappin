# Project name used for resource naming
project_name = "skinmaker-agents"

# Your Production Google Cloud project id
prod_project_id = "ingo-scan-3d"

# Your Staging / Test Google Cloud project id
staging_project_id = "ingo-scan-3d"

# Your Google Cloud project ID that will be used to host the Cloud Build pipelines.
cicd_runner_project_id = "ingo-scan-3d"
# Name of the host connection you created in Cloud Build
host_connection_name = "git-skinmaker-agents"
github_pat_secret_id = "github-pat"

repository_owner = "SkinScrappin"

# Name of the repository you added to Cloud Build
repository_name = "skinmaker-agents"

# The Google Cloud region you will use to deploy the infrastructure
region = "us-central1"
