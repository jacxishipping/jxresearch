provider "aws" {
  region = "us-east-2"
}

module "core" {
  source            = "../../modules/core"
  environment       = "prod"
  db_instance_class = "db.r6g.large"
  api_desired_count = 3
}
