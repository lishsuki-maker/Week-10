Deployment

The initial deployment is performed by the repository owner using Terraform to provision the required AWS infrastructure.

1. Clone the repository
git clone git@github.com:lishsuki-maker/Week-10.git

2. Navigate to the Terraform directory
cd Week-10/terraform

3. Run the following Terraform commands in order to format, initialise, plan and provision the required AWS infrastructure:
terraform fmt
terraform init
terraform plan
terraform apply

4. When prompted to provide a value for var.image_tag, enter f37c2b527cffa8b889e739311c7a908d4849d12e, which corresponds to the initial Docker image tag (Git commit SHA) already pushed to Amazon ECR.
Subsequent application deployments are automated through GitHub Actions when changes are pushed to the main branch, and changes to files under runbooks/ trigger the runbook synchronisation workflow.


Testing

Testing is performed through the Application Load Balancer (ALB). This requires setting the ALB URL as an environment variable:
export ALB_URL="http://edrina-stratacase-lb-952484048.ap-southeast-2.elb.amazonaws.com"

For each fault, use the corresponding command to trigger the error:

Database Timeout:
curl -i -X POST "$ALB_URL/simulate/db-timeout"

Missing Secret:
curl -i -X POST "$ALB_URL/simulate/missing-secret"

E-Filing Service Unavailable (503):
curl -i -X POST "$ALB_URL/simulate/efiling-503"

Disk Full:
curl -i -X POST "$ALB_URL/simulate/disk-full"


Destroying the Infrastructure

All infrastructure provisioned through Terraform can be destroyed by running terraform destroy from within the terraform directory.
terraform destroy
