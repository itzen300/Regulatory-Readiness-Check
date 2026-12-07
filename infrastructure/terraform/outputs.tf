output "db_endpoint" { value = aws_db_instance.main.endpoint }
output "reports_bucket" { value = aws_s3_bucket.b["reports"].id }
output "kms_key_arn" { value = aws_kms_key.main.arn }
