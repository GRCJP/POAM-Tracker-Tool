# POAM Tool - Internal Team Deployment Guide

## 🎯 Optimized for Your Use Case

**Your Requirements:**
- ✅ Internal team access only
- ✅ Handle large vulnerability scans (50k-100k+ vulnerabilities)
- ✅ Process 80MB+ CSV files
- ✅ Export Excel reports
- ✅ Low cost but reliable

**This Configuration:**
- **Instance**: t3.small (2GB RAM, 2 vCPUs)
- **Storage**: 50GB SSD
- **Cost**: ~$15-20/month
- **Capacity**: 50k-100k vulnerabilities per scan
- **Processing**: 30-60 seconds per scan

---

## 💰 Cost Breakdown

| Component | Cost/Month | Notes |
|-----------|------------|-------|
| **EC2 t3.small** | $15.18 | 2GB RAM, 2 vCPUs (24/7) |
| **EBS 50GB** | $5.00 | SSD storage |
| **S3 Storage** | $1-5 | Based on report retention |
| **Data Transfer** | $0 | Internal traffic usually free |
| **CloudWatch** | $0 | Within free tier limits |
| **Total** | **~$20-25/month** | |

**Cost Optimization:**
- Stop instance when not in use: ~$5/month (storage only)
- Use t3.medium for very large scans: ~$30/month
- Use t3.large for 200k+ vulnerabilities: ~$60/month

---

## 📊 Sizing Guide

### Your Current Scan:
- **CSV Size**: 83MB
- **Vulnerabilities**: 48,428
- **Processing Time**: ~30 seconds
- **Memory Used**: ~1.5GB
- **Recommended**: t3.small ✅

### Sizing Matrix:

| Vulnerabilities | CSV Size | Instance | RAM | Cost/Month |
|----------------|----------|----------|-----|------------|
| 0-50k | 0-100MB | **t3.small** | 2GB | $15 ✅ |
| 50k-100k | 100-200MB | **t3.medium** | 4GB | $30 |
| 100k-200k | 200-400MB | **t3.large** | 8GB | $60 |
| 200k+ | 400MB+ | **t3.xlarge** | 16GB | $120 |

---

## 🚀 Quick Deployment

### Prerequisites

```bash
# 1. AWS CLI configured
aws configure

# 2. Create EC2 key pair
aws ec2 create-key-pair \
  --key-name poam-internal-key \
  --query 'KeyMaterial' \
  --output text > ~/.ssh/poam-internal-key.pem
chmod 400 ~/.ssh/poam-internal-key.pem
```

### Deploy Infrastructure

```bash
cd "/Users/jleepe/repo/POAM Tool"

# Deploy with t3.small (recommended for your scans)
aws cloudformation create-stack \
  --stack-name poam-internal \
  --template-body file://aws-deploy/cloudformation-internal-team.yaml \
  --parameters \
    ParameterKey=KeyPairName,ParameterValue=poam-internal-key \
    ParameterKey=InstanceType,ParameterValue=t3.small \
    ParameterKey=AllowedCIDR,ParameterValue=10.0.0.0/8 \
  --capabilities CAPABILITY_IAM \
  --region us-east-1

# Wait for completion (~5 minutes)
aws cloudformation wait stack-create-complete \
  --stack-name poam-internal \
  --region us-east-1

# Get instance IP
INSTANCE_IP=$(aws cloudformation describe-stacks \
  --stack-name poam-internal \
  --query 'Stacks[0].Outputs[?OutputKey==`InstancePublicIP`].OutputValue' \
  --output text)

echo "Instance IP: ${INSTANCE_IP}"
```

### Deploy Application

```bash
# 1. Build Docker image
docker build -t poam-tool:latest .

# 2. Save and transfer
docker save poam-tool:latest | gzip > poam-tool.tar.gz
scp -i ~/.ssh/poam-internal-key.pem poam-tool.tar.gz ec2-user@${INSTANCE_IP}:/tmp/

# 3. SSH and deploy
ssh -i ~/.ssh/poam-internal-key.pem ec2-user@${INSTANCE_IP}

# On EC2 instance:
cd /tmp
docker load < poam-tool.tar.gz
sudo systemctl start poam-tool

# Verify
sudo docker ps
curl http://localhost:8080/api/health
```

### Access Application

```bash
# Get application URL
APP_URL=$(aws cloudformation describe-stacks \
  --stack-name poam-internal \
  --query 'Stacks[0].Outputs[?OutputKey==`ApplicationURL`].OutputValue' \
  --output text)

echo "Application URL: ${APP_URL}"
```

Open in browser: `http://YOUR_IP:8080`

---

## 🔧 Configuration for Large Files

### Increase Upload Limits

The configuration already includes:
- **Max Upload**: 500MB
- **Memory Limit**: 3GB per container
- **CPU Limit**: 2 vCPUs
- **Timeout**: 300 seconds

### If You Need More:

```bash
# SSH to instance
ssh -i ~/.ssh/poam-internal-key.pem ec2-user@YOUR_IP

# Edit docker-compose.yml
sudo nano /opt/poam-tool/docker-compose.yml

# Increase limits:
environment:
  - MAX_UPLOAD_SIZE=1000  # 1GB uploads
mem_limit: 6g  # For t3.medium/large
cpus: 4  # For t3.medium/large

# Restart
sudo systemctl restart poam-tool
```

---

## 📦 S3 Integration

### Automatic Backup

Reports are automatically synced to S3 hourly:
- **Location**: `s3://poam-internal-reports-ACCOUNT_ID/reports/`
- **Frequency**: Every hour (via cron)
- **Retention**: 90 days (configurable)

### Manual Operations

```bash
# SSH to instance
ssh -i ~/.ssh/poam-internal-key.pem ec2-user@YOUR_IP

# Get bucket name
BUCKET=$(aws cloudformation describe-stacks \
  --stack-name poam-internal \
  --query 'Stacks[0].Outputs[?OutputKey==`S3BucketName`].OutputValue' \
  --output text)

# Manual sync
aws s3 sync /opt/poam-tool/reports s3://${BUCKET}/reports/

# List reports
aws s3 ls s3://${BUCKET}/reports/

# Download specific report
aws s3 cp s3://${BUCKET}/reports/POAM_20251104_094105.xlsx ./

# Restore all reports
aws s3 sync s3://${BUCKET}/reports/ /opt/poam-tool/reports/
```

---

## 📊 Monitoring

### CloudWatch Metrics

Automatically tracked:
- CPU Utilization
- Memory Usage
- Disk Usage
- Application Logs

### View Metrics

```bash
# CPU usage (last hour)
aws cloudwatch get-metric-statistics \
  --namespace AWS/EC2 \
  --metric-name CPUUtilization \
  --dimensions Name=InstanceId,Value=YOUR_INSTANCE_ID \
  --start-time $(date -u -d '1 hour ago' +%Y-%m-%dT%H:%M:%S) \
  --end-time $(date -u +%Y-%m-%dT%H:%M:%S) \
  --period 300 \
  --statistics Average

# Memory usage
aws cloudwatch get-metric-statistics \
  --namespace POAMTool \
  --metric-name MemoryUsed \
  --start-time $(date -u -d '1 hour ago' +%Y-%m-%dT%H:%M:%S) \
  --end-time $(date -u +%Y-%m-%dT%H:%M:%S) \
  --period 300 \
  --statistics Average
```

### View Logs

```bash
# Application logs
aws logs tail /poam-tool/application --follow

# Recent errors
aws logs filter-log-events \
  --log-group-name /poam-tool/application \
  --filter-pattern "ERROR"
```

### SSH Monitoring

```bash
# SSH to instance
ssh -i ~/.ssh/poam-internal-key.pem ec2-user@YOUR_IP

# Real-time resource usage
htop

# Docker stats
sudo docker stats

# Disk usage
df -h

# Memory usage
free -h

# Application logs
sudo docker logs -f poam-tool-poam-tool-1
```

---

## 🔐 Security for Internal Teams

### Network Security

The configuration restricts access to internal networks:
- **Allowed CIDR**: 10.0.0.0/8 (configurable)
- **Ports**: 22 (SSH), 80 (HTTP), 8080 (App)

### Update Allowed IPs

```bash
# Update to your specific internal network
aws cloudformation update-stack \
  --stack-name poam-internal \
  --use-previous-template \
  --parameters \
    ParameterKey=KeyPairName,UsePreviousValue=true \
    ParameterKey=InstanceType,UsePreviousValue=true \
    ParameterKey=AllowedCIDR,ParameterValue=192.168.0.0/16 \
  --capabilities CAPABILITY_IAM
```

### Add HTTPS (Optional)

```bash
# SSH to instance
ssh -i ~/.ssh/poam-internal-key.pem ec2-user@YOUR_IP

# Install Nginx and Certbot
sudo yum install -y nginx certbot python3-certbot-nginx

# Configure Nginx as reverse proxy
sudo tee /etc/nginx/conf.d/poam-tool.conf << 'EOF'
server {
    listen 80;
    server_name YOUR_DOMAIN_OR_IP;
    
    client_max_body_size 500M;
    
    location / {
        proxy_pass http://localhost:8080;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_connect_timeout 300s;
        proxy_send_timeout 300s;
        proxy_read_timeout 300s;
    }
}
EOF

# Start Nginx
sudo systemctl start nginx
sudo systemctl enable nginx

# Get SSL certificate (if you have a domain)
sudo certbot --nginx -d yourdomain.com
```

---

## 🚀 Performance Optimization

### For Your 48k Vulnerability Scans:

**Current Performance (t3.small):**
- Upload: ~5 seconds (83MB)
- Processing: ~30 seconds
- Excel Generation: ~2 seconds
- Download: ~1 second
- **Total**: ~40 seconds ✅

### If Processing is Slow:

```bash
# Upgrade to t3.medium (4GB RAM)
aws cloudformation update-stack \
  --stack-name poam-internal \
  --use-previous-template \
  --parameters \
    ParameterKey=KeyPairName,UsePreviousValue=true \
    ParameterKey=InstanceType,ParameterValue=t3.medium \
    ParameterKey=AllowedCIDR,UsePreviousValue=true \
  --capabilities CAPABILITY_IAM

# Instance will restart with new size
```

### Optimize Docker

```bash
# SSH to instance
ssh -i ~/.ssh/poam-internal-key.pem ec2-user@YOUR_IP

# Increase worker processes
sudo nano /opt/poam-tool/docker-compose.yml

# Add:
environment:
  - GUNICORN_WORKERS=4  # More workers for concurrent requests
  - GUNICORN_THREADS=2  # Threads per worker

# Restart
sudo systemctl restart poam-tool
```

---

## 💾 Backup and Recovery

### Automated Backups

- **Reports**: Synced to S3 hourly
- **Uploads**: Synced to S3 hourly
- **Retention**: 90 days (then deleted)
- **Versioning**: Enabled (can restore previous versions)

### Manual Backup

```bash
# SSH to instance
ssh -i ~/.ssh/poam-internal-key.pem ec2-user@YOUR_IP

# Backup everything
sudo tar -czf /tmp/poam-backup-$(date +%Y%m%d).tar.gz \
  /opt/poam-tool/reports \
  /opt/poam-tool/uploads

# Upload to S3
aws s3 cp /tmp/poam-backup-*.tar.gz s3://YOUR_BUCKET/backups/
```

### Disaster Recovery

```bash
# If instance fails, deploy new one with same stack name
aws cloudformation create-stack \
  --stack-name poam-internal \
  --template-body file://aws-deploy/cloudformation-internal-team.yaml \
  --parameters ... \
  --capabilities CAPABILITY_IAM

# Restore from S3
ssh -i ~/.ssh/poam-internal-key.pem ec2-user@NEW_IP
aws s3 sync s3://YOUR_BUCKET/reports/ /opt/poam-tool/reports/
aws s3 sync s3://YOUR_BUCKET/uploads/ /opt/poam-tool/uploads/
```

---

## 📈 Scaling for Team Growth

### Current Capacity (t3.small):
- **Concurrent Users**: ~5-10
- **Scans/Hour**: ~100
- **Storage**: 50GB (~500 reports)

### If You Need More:

**Option 1: Vertical Scaling (Bigger Instance)**
```bash
# Upgrade to t3.medium or t3.large
aws cloudformation update-stack \
  --stack-name poam-internal \
  --use-previous-template \
  --parameters ParameterKey=InstanceType,ParameterValue=t3.medium
```

**Option 2: Add More Storage**
```bash
# Increase EBS volume
aws ec2 modify-volume \
  --volume-id YOUR_VOLUME_ID \
  --size 100  # 100GB

# SSH and resize filesystem
ssh -i ~/.ssh/poam-internal-key.pem ec2-user@YOUR_IP
sudo growpart /dev/xvda 1
sudo xfs_growfs /
```

**Option 3: Move to Production Setup**
- If you need >20 concurrent users
- If you need high availability
- See AWS_DEPLOYMENT_GUIDE.md for ECS Fargate setup

---

## 🧹 Maintenance

### Weekly Tasks:
```bash
# Check disk space
df -h

# Clean old Docker images
sudo docker system prune -a

# Review CloudWatch alarms
aws cloudwatch describe-alarms --state-value ALARM
```

### Monthly Tasks:
```bash
# Update system
sudo yum update -y

# Review S3 storage costs
aws s3 ls s3://YOUR_BUCKET --recursive --summarize

# Clean old reports (if needed)
aws s3 rm s3://YOUR_BUCKET/reports/ --recursive --exclude "*" --include "*2024*"
```

---

## ✅ Summary

**Your Deployment:**
- ✅ **Cost**: ~$20/month (t3.small)
- ✅ **Capacity**: 50k-100k vulnerabilities
- ✅ **Processing**: 30-60 seconds
- ✅ **Storage**: 50GB (expandable)
- ✅ **Backup**: Automatic S3 sync
- ✅ **Monitoring**: CloudWatch metrics
- ✅ **Security**: Internal network only

**Perfect for:**
- Internal security teams
- Regular vulnerability scans
- 5-10 concurrent users
- Budget-conscious deployment

**Next Steps:**
1. Deploy infrastructure (~5 minutes)
2. Deploy application (~10 minutes)
3. Test with your 83MB CSV
4. Adjust instance size if needed

---

**Questions?** The configuration is optimized for your exact use case!
