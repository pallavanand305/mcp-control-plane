output "alb_dns_name" {
  value = aws_lb.this.dns_name
}

output "gateway_url" {
  value = "https://${aws_lb.this.dns_name}"
}

output "alarm_topic_arn" {
  value = aws_sns_topic.alerts.arn
}

output "rds_address" {
  value = aws_db_instance.postgres.address
}

output "redis_address" {
  value = aws_elasticache_replication_group.redis.primary_endpoint_address
}

output "ecs_cluster" {
  value = aws_ecs_cluster.this.name
}
