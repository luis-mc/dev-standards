resource "aws_db_instance" "main" {
  region              = "eu-west-1"
  storage_encrypted   = false
  publicly_accessible = true
}
resource "aws_db_instance" "replica" {
  storage_encrypted   = true
  publicly_accessible = false
}
