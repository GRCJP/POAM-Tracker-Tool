# POAM Tool - AWS Deployment Guide

## 🚀 Overview

This guide covers deploying the POAM Tool web application to AWS using ECS Fargate with complete infrastructure automation.

---

## 📋 Prerequisites

### Required Tools:
- AWS CLI configured with appropriate credentials
- Docker Desktop installed and running
- AWS Account with appropriate permissions

### AWS Permissions Needed:
- ECS (Elastic Container Service)
- ECR (Elastic Container Registry)
- VPC, Subnets, Security Groups
- Application Load Balancer
- EFS (Elastic File System)
- CloudWatch Logs
- IAM Roles

---

## 🏗️ Architecture

```
Internet
    ↓
Application Load Balancer (ALB)
    ↓
ECS Fargate Tasks (2+ instances)
    ↓
EFS (Persistent Storage)
    ├── /reports (Generated POA&M reports)
    └── /uploads (Uploaded CSV files)
```

### Components:
- **ECS Fargate**: Serverless container orchestration
- **ALB**: Load balancing and health checks
- **EFS**: Persistent file storage across containers
- **ECR**: Docker image registry
- **CloudWatch**: Logging and monitoring

---

## 🚀 Deployment Options

### Option 1: Automated CloudFormation Deployment (Recommended)

#### Step 1: Deploy Infrastructure

```bash
# Navigate to project directory
cd "/Users/jleepe/repo/POAM Tool"

# Deploy CloudFormation stack
aws cloudformation create-stack \
  --stack-name poam-tool-prod \
  --template-body file://aws-deploy/cloudformation-template.yaml \
  --capabilities CAPABILITY_IAM \
  --region us-east-1

# Wait for stack creation (takes ~10 minutes)
aws cloudformation wait stack-create-complete \
  --stack-name poam-tool-prod \
  --region us-east-1

# Get outputs
aws cloudformation describe-stacks \
  --stack-name poam-tool-prod \
  --region us-east-1 \
  --query 'Stacks[0].Outputs'
```

#### Step 2: Build and Push Docker Image

```bash
# Get ECR repository URI from CloudFormation outputs
ECR_URI=$(aws cloudformation describe-stacks \
  --stack-name poam-tool-prod \
  --query 'Stacks[0].Outputs[?OutputKey==`ECRRepositoryURI`].OutputValue' \
  --output text)

# Build Docker image
docker build -t poam-tool:latest .

# Tag for ECR
docker tag poam-tool:latest ${ECR_URI}:latest

# Login to ECR
aws ecr get-login-password --region us-east-1 | \
  docker login --username AWS --password-stdin ${ECR_URI}

# Push image
docker push ${ECR_URI}:latest
```

#### Step 3: Update ECS Service

```bash
# Force new deployment with updated image
aws ecs update-service \
  --cluster poam-tool-prod-cluster \
  --service poam-tool-service \
  --force-new-deployment \
  --region us-east-1
```

#### Step 4: Access Application

```bash
# Get Load Balancer URL
ALB_URL=$(aws cloudformation describe-stacks \
  --stack-name poam-tool-prod \
  --query 'Stacks[0].Outputs[?OutputKey==`LoadBalancerURL`].OutputValue' \
  --output text)

echo "Application URL: ${ALB_URL}"
```

---

### Option 2: Using Deployment Script

```bash
# Make script executable
chmod +x aws-deploy/deploy.sh

# Edit script to set your configuration
# - AWS_REGION
# - ECS_CLUSTER
# - ECS_SERVICE

# Run deployment
./aws-deploy/deploy.sh
```

---

## 🔧 Configuration

### Environment Variables

Set in `task-definition.json` or CloudFormation template:

```json
{
  "environment": [
    {
      "name": "FLASK_ENV",
      "value": "production"
    },
    {
      "name": "PYTHONUNBUFFERED",
      "value": "1"
    },
    {
      "name": "MAX_UPLOAD_SIZE",
      "value": "200"
    }
  ]
}
```

### Resource Sizing

**Current Configuration:**
- **CPU**: 1024 (1 vCPU)
- **Memory**: 2048 MB (2 GB)
- **Workers**: 4 Gunicorn workers
- **Timeout**: 300 seconds (for large file processing)

**Adjust for your needs:**
- Small files (<50MB): 512 CPU, 1024 Memory
- Large files (>100MB): 2048 CPU, 4096 Memory

---

## 📊 Monitoring

### CloudWatch Logs

```bash
# View real-time logs
aws logs tail /ecs/poam-tool --follow --region us-east-1

# View specific time range
aws logs tail /ecs/poam-tool \
  --since 1h \
  --region us-east-1
```

### Health Checks

```bash
# Check service health
aws ecs describe-services \
  --cluster poam-tool-prod-cluster \
  --services poam-tool-service \
  --region us-east-1 \
  --query 'services[0].{Status:status,Running:runningCount,Desired:desiredCount,Health:healthCheckGracePeriodSeconds}'
```

### Application Health Endpoint

```bash
# Test health endpoint
curl http://YOUR-ALB-URL/api/health
```

Expected response:
```json
{
  "status": "healthy",
  "version": "2.0",
  "timestamp": "2025-11-04T16:40:00.000000"
}
```

---

## 🔐 Security

### Network Security:
- ✅ ALB only accepts HTTP/HTTPS (80/443)
- ✅ ECS tasks only accept traffic from ALB
- ✅ EFS only accessible from ECS tasks
- ✅ All traffic within VPC

### Data Security:
- ✅ EFS encrypted at rest
- ✅ ECR images scanned for vulnerabilities
- ✅ CloudWatch logs encrypted
- ✅ IAM roles with least privilege

### Recommendations:
1. **Add HTTPS**: Configure ACM certificate on ALB
2. **Add WAF**: Protect against common web exploits
3. **Add Cognito**: User authentication
4. **Enable VPC Flow Logs**: Network traffic monitoring

---

## 💰 Cost Estimation

**Monthly costs (us-east-1, 2 tasks running 24/7):**

| Service | Cost |
|---------|------|
| ECS Fargate (2 tasks, 1 vCPU, 2GB) | ~$60 |
| Application Load Balancer | ~$20 |
| EFS Storage (10 GB) | ~$3 |
| Data Transfer (50 GB) | ~$5 |
| CloudWatch Logs (5 GB) | ~$3 |
| **Total** | **~$91/month** |

**Cost Optimization:**
- Use Auto Scaling (scale to 0 during off-hours)
- Use Fargate Spot for non-production
- Enable EFS Lifecycle Management
- Set CloudWatch log retention to 7-30 days

---

## 🔄 Updates and Maintenance

### Deploying Updates

```bash
# 1. Build new image
docker build -t poam-tool:latest .

# 2. Tag with version
docker tag poam-tool:latest ${ECR_URI}:v2.1.0
docker tag poam-tool:latest ${ECR_URI}:latest

# 3. Push to ECR
docker push ${ECR_URI}:v2.1.0
docker push ${ECR_URI}:latest

# 4. Update service
aws ecs update-service \
  --cluster poam-tool-prod-cluster \
  --service poam-tool-service \
  --force-new-deployment \
  --region us-east-1
```

### Rolling Back

```bash
# List previous task definitions
aws ecs list-task-definitions \
  --family-prefix poam-tool \
  --region us-east-1

# Update service to previous version
aws ecs update-service \
  --cluster poam-tool-prod-cluster \
  --service poam-tool-service \
  --task-definition poam-tool:PREVIOUS_VERSION \
  --region us-east-1
```

---

## 🧪 Testing

### Local Docker Testing

```bash
# Build image
docker build -t poam-tool:latest .

# Run locally
docker run -p 8080:8080 \
  -v $(pwd)/reports:/app/reports \
  -v $(pwd)/webapp/uploads:/app/webapp/uploads \
  poam-tool:latest

# Test
curl http://localhost:8080/api/health
```

### Load Testing

```bash
# Install Apache Bench
brew install apache-bench

# Test with 100 concurrent requests
ab -n 1000 -c 100 http://YOUR-ALB-URL/api/health
```

---

## 🐛 Troubleshooting

### Issue: Tasks keep restarting

**Check:**
1. CloudWatch logs for errors
2. Health check endpoint responding
3. Sufficient memory/CPU allocated

```bash
# View task failures
aws ecs describe-tasks \
  --cluster poam-tool-prod-cluster \
  --tasks $(aws ecs list-tasks --cluster poam-tool-prod-cluster --query 'taskArns[0]' --output text) \
  --region us-east-1
```

### Issue: Can't access application

**Check:**
1. Security group allows traffic
2. ALB health checks passing
3. ECS service has running tasks

```bash
# Check target health
aws elbv2 describe-target-health \
  --target-group-arn YOUR-TARGET-GROUP-ARN \
  --region us-east-1
```

### Issue: File uploads failing

**Check:**
1. EFS mounted correctly
2. IAM permissions for EFS
3. Sufficient EFS storage

```bash
# Check EFS mount targets
aws efs describe-mount-targets \
  --file-system-id YOUR-EFS-ID \
  --region us-east-1
```

---

## 🧹 Cleanup

### Delete Everything

```bash
# Delete CloudFormation stack (removes all resources)
aws cloudformation delete-stack \
  --stack-name poam-tool-prod \
  --region us-east-1

# Wait for deletion
aws cloudformation wait stack-delete-complete \
  --stack-name poam-tool-prod \
  --region us-east-1

# Delete ECR images (optional)
aws ecr batch-delete-image \
  --repository-name poam-tool \
  --image-ids imageTag=latest \
  --region us-east-1
```

---

## 📚 Additional Resources

- [AWS ECS Documentation](https://docs.aws.amazon.com/ecs/)
- [AWS Fargate Pricing](https://aws.amazon.com/fargate/pricing/)
- [EFS Best Practices](https://docs.aws.amazon.com/efs/latest/ug/performance.html)
- [Docker Best Practices](https://docs.docker.com/develop/dev-best-practices/)

---

## ✅ Local Development Still Works!

The web application continues to work locally:

```bash
# Activate virtual environment
source .venv/bin/activate

# Run locally (development mode)
python3 webapp/app.py

# Access at: http://localhost:5001
```

**OR** use Docker locally:

```bash
# Build and run with Docker Compose
docker-compose up

# Access at: http://localhost:8080
```

---

**Questions?** Check the troubleshooting section or review CloudWatch logs for detailed error messages.
