variable "region" {
  type    = string
  default = "ap-south-1" # Mumbai: keeps personal data in India by default
}
variable "name" {
  type    = string
  default = "dpdpa-readiness"
}
variable "vpc_cidr" {
  type    = string
  default = "10.20.0.0/16"
}
variable "db_instance_class" {
  type    = string
  default = "db.t4g.small"
}
variable "db_password" {
  type        = string
  sensitive   = true
  description = "Supply via TF_VAR_db_password or a secrets manager; never commit."
}
variable "availability_zones" {
  type    = list(string)
  default = ["ap-south-1a", "ap-south-1b"]
}
