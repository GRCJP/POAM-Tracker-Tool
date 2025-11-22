# POAM Tool - Free Tier / Low Cost Deployment

## 💰 Cost Comparison

### Original Setup (NOT Free Tier):
| Component | Cost/Month |
|-----------|------------|
| ECS Fargate (2 tasks) | $60 |
| Application Load Balancer | $20 |
| EFS | $3 |
| **Total** | **$91/month** ❌ |

### Free Tier Setup (THIS GUIDE):
| Component | Cost/Month |
|-----------|------------|
| EC2 t3.micro | **FREE** (750 hrs/month for 12 months) |
| S3 (5GB) | **FREE** (12 months) |
| EBS (20GB) | **FREE** (30GB free tier) |
| Data Transfer (100GB) | **FREE** |
| **Total (First Year)** | **$0** ✅ |
| **After Free Tier** | **~$8-10/month** ✅ |

---

## 🏗️ Free Tier Architecture

```
Internet
    ↓
EC2 t3.micro (Free Tier)
    ├── Docker Container (POAM Tool)
    ├── Local Storage (/opt/poam-tool)
    └── S3 Bucket (Reports backup)
```

### Components:
- **EC2 t3.micro**: Single instance (free tier: 750 hours/month)
- **S3**: Report storage and backup (free tier: 5GB)
- **EBS**: 20GB volume (free tier: 30GB)
- **Elastic IP**: Static IP address (free while attached)
- **CloudWatch**: Basic monitoring (free tier: 10 metrics)

---

## 🚀 Deployment Steps

### Prerequisites

1. **AWS Account** with free tier available
2. **EC2 Key Pair** created in AWS Console
3. **AWS CLI** configured

```bash
# Install AWS CLI
pip install awscli

# Configure
aws configure
```

### Step 1: Create EC2 Key Pair

```bash
# Create key pair in AWS Console
# OR via CLI:
aws ec2 create-key-pair \
  --key-name poam-tool-key \
  --query 'KeyMaterial' \
  --output text > ~/.ssh/poam-tool-key.pem

chmod 400 ~/.ssh/poam-tool-key.pem
```

### Step 2: Deploy Infrastructure

```bash
cd "/Users/jleepe/repo/POAM Tool"

# Deploy CloudFormation stack
aws cloudformation create-stack \
  --stack-name poam-tool-freetier \
  --template-body file://aws-deploy/cloudformation-freetier.yaml \
  --parameters ParameterKey=KeyPairName,ParameterValue=poam-tool-key \
               ParameterKey=AllowedSSHIP,ParameterValue=$(curl -s ifconfig.me)/32 \
  --capabilities CAPABILITY_IAM \
  --region us-east-1

# Wait for completion (~5 minutes)
aws cloudformation wait stack-create-complete \
  --stack-name poam-tool-freetier \
  --region us-east-1

# Get outputs
aws cloudformation describe-stacks \
  --stack-name poam-tool-freetier \
  --query 'Stacks[0].Outputs' \
  --region us-east-1
```

### Step 3: Build and Push Docker Image

```bash
# Get instance IP
INSTANCE_IP=$(aws cloudformation describe-stacks \
  --stack-name poam-tool-freetier \
  --query 'Stacks[0].Outputs[?OutputKey==`InstancePublicIP`].OutputValue' \
  --output text)

# Build Docker image
docker build -t poam-tool:latest .

# Save image to tar
docker save poam-tool:latest | gzip > poam-tool.tar.gz

# Copy to EC2
scp -i ~/.ssh/poam-tool-key.pem poam-tool.tar.gz ec2-user@${INSTANCE_IP}:/tmp/

# SSH to instance
ssh -i ~/.ssh/poam-tool-key.pem ec2-user@${INSTANCE_IP}

# On EC2 instance:
cd /tmp
docker load < poam-tool.tar.gz

# Update docker-compose.yml
sudo sed -i 's|YOUR_ECR_REPO_URI:latest|poam-tool:latest|' /opt/poam-tool/docker-compose.yml

# Start application
sudo systemctl start poam-tool

# Check status
sudo docker ps
```

### Step 4: Access Application

```bash
# Get application URL
APP_URL=$(aws cloudformation describe-stacks \
  --stack-name poam-tool-freetier \
  --query 'Stacks[0].Outputs[?OutputKey==`ApplicationURL`].OutputValue' \
  --output text)

echo "Application URL: ${APP_URL}"
```

Open in browser: `http://YOUR_IP:8080`

---

## 🔧 Management

### Start/Stop Application

```bash
# SSH to instance
ssh -i ~/.ssh/poam-tool-key.pem ec2-user@YOUR_IP

# Start
sudo systemctl start poam-tool

# Stop
sudo systemctl stop poam-tool

# Restart
sudo systemctl restart poam-tool

# Check status
sudo systemctl status poam-tool
sudo docker ps
```

### View Logs

```bash
# Application logs
sudo docker logs -f poam-tool-poam-tool-1

# System logs
sudo journalctl -u poam-tool -f
```

### Update Application

```bash
# Build new image locally
docker build -t poam-tool:latest .
docker save poam-tool:latest | gzip > poam-tool.tar.gz

# Copy to EC2
scp -i ~/.ssh/poam-tool-key.pem poam-tool.tar.gz ec2-user@YOUR_IP:/tmp/

# SSH and update
ssh -i ~/.ssh/poam-tool-key.pem ec2-user@YOUR_IP
cd /tmp
docker load < poam-tool.tar.gz
sudo systemctl restart poam-tool
```

---

## 💾 Backup to S3

### Manual Backup

```bash
# SSH to instance
ssh -i ~/.ssh/poam-tool-key.pem ec2-user@YOUR_IP

# Backup reports to S3
aws s3 sync /opt/poam-tool/reports s3://YOUR-BUCKET-NAME/reports/

# Restore from S3
aws s3 sync s3://YOUR-BUCKET-NAME/reports/ /opt/poam-tool/reports/
```

### Automated Backup (Cron)

```bash
# SSH to instance
ssh -i ~/.ssh/poam-tool-key.pem ec2-user@YOUR_IP

# Create backup script
sudo tee /usr/local/bin/backup-reports.sh << 'EOF'
#!/bin/bash
BUCKET=$(aws cloudformation describe-stacks \
  --stack-name poam-tool-freetier \
  --query 'Stacks[0].Outputs[?OutputKey==`S3BucketName`].OutputValue' \
  --output text)

aws s3 sync /opt/poam-tool/reports s3://${BUCKET}/reports/ --delete
EOF

sudo chmod +x /usr/local/bin/backup-reports.sh

# Add to cron (daily at 2 AM)
(crontab -l 2>/dev/null; echo "0 2 * * * /usr/local/bin/backup-reports.sh") | crontab -
```

---

## 📊 Monitoring

### CloudWatch Metrics (Free Tier)

```bash
# View CPU utilization
aws cloudwatch get-metric-statistics \
  --namespace AWS/EC2 \
  --metric-name CPUUtilization \
  --dimensions Name=InstanceId,Value=YOUR_INSTANCE_ID \
  --start-time $(date -u -d '1 hour ago' +%Y-%m-%dT%H:%M:%S) \
  --end-time $(date -u +%Y-%m-%dT%H:%M:%S) \
  --period 300 \
  --statistics Average
```

### Check Instance Health

```bash
# SSH to instance
ssh -i ~/.ssh/poam-tool-key.pem ec2-user@YOUR_IP

# Check disk space
df -h

# Check memory
free -h

# Check Docker
sudo docker stats --no-stream

# Check application health
curl http://localhost:8080/api/health
```

---

## 💰 Cost Optimization

### Free Tier Limits (First 12 Months):
- ✅ **EC2**: 750 hours/month of t2.micro or t3.micro
- ✅ **S3**: 5GB storage, 20,000 GET requests, 2,000 PUT requests
- ✅ **EBS**: 30GB of General Purpose (SSD) or Magnetic storage
- ✅ **Data Transfer**: 100GB/month outbound
- ✅ **CloudWatch**: 10 custom metrics, 5GB log ingestion

### After Free Tier:
- **EC2 t3.micro**: ~$7.50/month (24/7)
- **S3 (10GB)**: ~$0.23/month
- **EBS (20GB)**: ~$2/month
- **Data Transfer**: First 100GB free
- **Total**: ~$10/month

### Tips to Stay Free/Low Cost:
1. **Stop instance when not in use** (only pay for storage)
2. **Use S3 lifecycle policies** (delete old reports after 30 days)
3. **Monitor usage** in AWS Cost Explorer
4. **Set billing alerts** (free)

---

## 🔐 Security

### Recommended Security Improvements:

1. **Restrict SSH Access**
```bash
# Update security group to only allow your IP
aws ec2 authorize-security-group-ingress \
  --group-id YOUR_SG_ID \
  --protocol tcp \
  --port 22 \
  --cidr YOUR_IP/32
```

2. **Enable HTTPS** (Free with Let's Encrypt)
```bash
# SSH to instance
ssh -i ~/.ssh/poam-tool-key.pem ec2-user@YOUR_IP

# Install Certbot
sudo yum install -y certbot python3-certbot-nginx

# Get certificate (requires domain name)
sudo certbot --nginx -d yourdomain.com
```

3. **Enable CloudWatch Alarms** (Free tier: 10 alarms)
```bash
# Create CPU alarm
aws cloudwatch put-metric-alarm \
  --alarm-name poam-tool-high-cpu \
  --alarm-description "Alert when CPU exceeds 80%" \
  --metric-name CPUUtilization \
  --namespace AWS/EC2 \
  --statistic Average \
  --period 300 \
  --threshold 80 \
  --comparison-operator GreaterThanThreshold \
  --evaluation-periods 2
```

---

## 🧹 Cleanup

### Delete Everything

```bash
# Delete CloudFormation stack
aws cloudformation delete-stack \
  --stack-name poam-tool-freetier \
  --region us-east-1

# Wait for deletion
aws cloudformation wait stack-delete-complete \
  --stack-name poam-tool-freetier \
  --region us-east-1

# Delete S3 bucket (if not empty)
BUCKET=$(aws cloudformation describe-stacks \
  --stack-name poam-tool-freetier \
  --query 'Stacks[0].Outputs[?OutputKey==`S3BucketName`].OutputValue' \
  --output text)

aws s3 rm s3://${BUCKET} --recursive
aws s3 rb s3://${BUCKET}
```

---

## 🆘 Troubleshooting

### Application won't start

```bash
# Check Docker logs
sudo docker logs poam-tool-poam-tool-1

# Check system logs
sudo journalctl -u poam-tool -n 50

# Restart Docker
sudo systemctl restart docker
sudo systemctl restart poam-tool
```

### Can't connect to instance

```bash
# Check security group allows your IP
aws ec2 describe-security-groups \
  --group-ids YOUR_SG_ID

# Check instance is running
aws ec2 describe-instances \
  --instance-ids YOUR_INSTANCE_ID \
  --query 'Reservations[0].Instances[0].State'
```

### Out of disk space

```bash
# SSH to instance
ssh -i ~/.ssh/poam-tool-key.pem ec2-user@YOUR_IP

# Check disk usage
df -h

# Clean up Docker
sudo docker system prune -a

# Clean up old reports
sudo find /opt/poam-tool/reports -mtime +30 -delete
```

---

## ✅ Summary

**Free Tier Deployment:**
- ✅ **Cost**: FREE for 12 months, then ~$10/month
- ✅ **Setup Time**: ~15 minutes
- ✅ **Maintenance**: Minimal (stop/start as needed)
- ✅ **Scalability**: Good for small teams (<10 users)
- ✅ **Backup**: S3 integration included

**Perfect for:**
- Personal use
- Small teams
- Development/testing
- Budget-conscious deployments

**Not suitable for:**
- High availability requirements (single instance)
- Heavy concurrent usage (>10 simultaneous users)
- Enterprise production (use ECS Fargate instead)

---

**Questions?** Check the troubleshooting section or AWS Free Tier documentation.
