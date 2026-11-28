output "vpc_id" {
  value       = module.vpc.vpc_id
}

output "alb_dns_name" {
  value       = aws_lb.stratacase.dns_name
}

output "alb_url" {
  value       = "http://${aws_lb.stratacase.dns_name}"
}

output "ecr_repository_url" {
  value       = aws_ecr_repository.stratacase.repository_url
}

output "ecs_cluster_name" {
  value       = aws_ecs_cluster.stratacase.name
}

output "cloudwatch_log_group" {
  value       = aws_cloudwatch_log_group.stratacase.name
}

output "ecs_service_name" {
  value       = aws_ecs_service.stratacase.name
}

output "github_actions_role_arn" {
  value = aws_iam_role.github_actions.arn
}

output "knowledge_base_id" {
  value = aws_bedrockagent_knowledge_base.runbooks.id
}

output "sns_topic_arn" {
  value = aws_sns_topic.triage.arn
}

output "lambda_function_name" {
  value = aws_lambda_function.triage.function_name
}
