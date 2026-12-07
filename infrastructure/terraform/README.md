# Terraform

Security-first AWS foundation (Mumbai region by default): KMS with rotation, private VPC with flow logs (365-day retention),
encrypted Multi-AZ PostgreSQL, private versioned KMS-encrypted S3 buckets with TLS-only policies, and a validated multi-region CloudTrail.

Not applied or `terraform validate`d in the authoring environment (no Terraform binary or AWS access). Checkov is part of CI.
Review and run `terraform init && terraform plan` in a sandbox account before use. Compute (ECS/EKS, load balancer, WAF) is left to the deployer.
