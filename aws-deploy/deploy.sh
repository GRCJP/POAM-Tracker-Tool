#!/bin/bash
# AWS ECS Deployment Script for POAM Tool

set -e

# Configuration
AWS_REGION="us-east-1"
ECR_REPOSITORY="poam-tool"
ECS_CLUSTER="poam-tool-cluster"
ECS_SERVICE="poam-tool-service"
TASK_FAMILY="poam-tool"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo "=================================="
echo "POAM Tool - AWS Deployment Script"
echo "=================================="
echo ""

# Get AWS Account ID
AWS_ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
echo -e "${GREEN}AWS Account ID: ${AWS_ACCOUNT_ID}${NC}"

# ECR Repository URL
ECR_URL="${AWS_ACCOUNT_ID}.dkr.ecr.${AWS_REGION}.amazonaws.com/${ECR_REPOSITORY}"

# Step 1: Build Docker image
echo ""
echo -e "${YELLOW}Step 1: Building Docker image...${NC}"
docker build -t ${ECR_REPOSITORY}:latest .

# Step 2: Tag image for ECR
echo ""
echo -e "${YELLOW}Step 2: Tagging image for ECR...${NC}"
docker tag ${ECR_REPOSITORY}:latest ${ECR_URL}:latest
docker tag ${ECR_REPOSITORY}:latest ${ECR_URL}:$(date +%Y%m%d-%H%M%S)

# Step 3: Login to ECR
echo ""
echo -e "${YELLOW}Step 3: Logging in to ECR...${NC}"
aws ecr get-login-password --region ${AWS_REGION} | docker login --username AWS --password-stdin ${ECR_URL}

# Step 4: Push image to ECR
echo ""
echo -e "${YELLOW}Step 4: Pushing image to ECR...${NC}"
docker push ${ECR_URL}:latest
docker push ${ECR_URL}:$(date +%Y%m%d-%H%M%S)

# Step 5: Update ECS service
echo ""
echo -e "${YELLOW}Step 5: Updating ECS service...${NC}"
aws ecs update-service \
    --cluster ${ECS_CLUSTER} \
    --service ${ECS_SERVICE} \
    --force-new-deployment \
    --region ${AWS_REGION}

echo ""
echo -e "${GREEN}✅ Deployment initiated successfully!${NC}"
echo ""
echo "Monitor deployment status:"
echo "  aws ecs describe-services --cluster ${ECS_CLUSTER} --services ${ECS_SERVICE} --region ${AWS_REGION}"
echo ""
echo "View logs:"
echo "  aws logs tail /ecs/poam-tool --follow --region ${AWS_REGION}"
