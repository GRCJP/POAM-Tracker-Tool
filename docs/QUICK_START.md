# POAM Tool - Quick Start Guide

## 🚀 Choose Your Deployment Method

### Option 1: Local Development (Fastest)

```bash
# 1. Activate virtual environment
source .venv/bin/activate

# 2. Run web application
python3 webapp/app.py

# 3. Open browser
# http://localhost:5001
```

---

### Option 2: Local Docker

```bash
# 1. Build and run
docker-compose up

# 2. Open browser
# http://localhost:8080
```

---

### Option 3: AWS Internal Team Deployment (Recommended) ⭐

```bash
# 1. Deploy infrastructure (~$20/month, handles large scans)
aws cloudformation create-stack \
  --stack-name poam-internal \
  --template-body file://aws-deploy/cloudformation-internal-team.yaml \
  --parameters \
    ParameterKey=KeyPairName,ParameterValue=YOUR_KEY_NAME \
    ParameterKey=InstanceType,ParameterValue=t3.small \
  --capabilities CAPABILITY_IAM

# 2. Wait for completion (~5 minutes)
aws cloudformation wait stack-create-complete \
  --stack-name poam-internal

# 3. Deploy application (see INTERNAL_TEAM_DEPLOYMENT.md)
```

**Cost**: ~$20/month  
**Capacity**: 50k-100k vulnerabilities, 83MB+ CSV files  
**Full guide:** See [INTERNAL_TEAM_DEPLOYMENT.md](aws-deploy/INTERNAL_TEAM_DEPLOYMENT.md)

---

### Option 4: AWS Free Tier (Personal/Testing Only)

```bash
# Deploy infrastructure (FREE for 12 months, but limited capacity)
aws cloudformation create-stack \
  --stack-name poam-tool-freetier \
  --template-body file://aws-deploy/cloudformation-freetier.yaml \
  --parameters ParameterKey=KeyPairName,ParameterValue=YOUR_KEY_NAME \
  --capabilities CAPABILITY_IAM
```

**Cost**: FREE (12 months), then ~$10/month  
**Capacity**: Small scans only (<10k vulnerabilities)  
**Full guide:** See [FREE_TIER_DEPLOYMENT.md](aws-deploy/FREE_TIER_DEPLOYMENT.md)

---

### Option 5: AWS Production Deployment (High Availability)

```bash
# 1. Deploy infrastructure (~$91/month)
aws cloudformation create-stack \
  --stack-name poam-tool-prod \
  --template-body file://aws-deploy/cloudformation-template.yaml \
  --capabilities CAPABILITY_IAM

# 2. Build and deploy
./aws-deploy/deploy.sh
```

**Cost**: ~$91/month  
**Full guide:** See [AWS_DEPLOYMENT_GUIDE.md](AWS_DEPLOYMENT_GUIDE.md)

---

## 📖 Using the Web Application

1. **Upload CSV**: Drag & drop Qualys CSV file
2. **Select Baseline**: Choose "Latest" or "None"
3. **Process**: Click "Process CSV & Generate POA&M"
4. **Download**: Download generated Excel report

---

## 🎯 Key Features

- ✅ **Smart Grouping**: Consolidates duplicate POAMs across OS platforms
- ✅ **Risk Acceptance**: Automatic splitting of ignored findings
- ✅ **Sub-Categorization**: Oracle, Apache properly categorized
- ✅ **Real-time Progress**: Live status updates
- ✅ **Job History**: Track and re-download previous reports

---

## 🔧 CLI Mode (Still Available)

```bash
# Process CSV via command line
python3 main.py --cli path/to/qualys.csv --output reports/
```

---

## 📊 What's New in v2.0

1. **Web Interface**: Modern drag & drop UI
2. **Application-First Grouping**: No more OS-based duplicates
3. **Risk Acceptance Tracking**: Separate POAMs for ignored findings
4. **AWS Ready**: Full CloudFormation deployment
5. **Docker Support**: Containerized for easy deployment

---

## 💡 Tips

- **Large Files**: Processing 50k+ vulnerabilities takes 2-3 minutes
- **Baseline**: Use "Latest" to track changes between scans
- **Risk Accepted**: Mark findings as "Ignored" in Qualys before export
- **Reports**: Stored in `reports/` directory with timestamp

---

## 🆘 Need Help?

- **Local Issues**: Check `reports/poam-tool.log`
- **AWS Issues**: Check CloudWatch logs `/ecs/poam-tool`
- **Web UI**: Open browser console (F12) for errors

---

**Ready to start?** Pick your deployment method above and get going! 🚀
