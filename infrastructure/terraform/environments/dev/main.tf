provider "aws" {
  region = "us-east-2"
}

module "core" {
  source            = "../../modules/core"
  environment       = "dev"
  db_instance_class = "db.t4g.micro"
  api_desired_count = 1
}
