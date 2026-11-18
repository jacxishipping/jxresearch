provider "aws" {
  region = "us-east-2"
}

module "core" {
  source            = "../../modules/core"
  environment       = "staging"
  db_instance_class = "db.t4g.small"
  api_desired_count = 2
}
