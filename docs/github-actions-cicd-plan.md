# GitHub Actions CI/CD Implementation Plan

## Multi-Stage Secure Deployment Architecture

### Overview
Three-stage deployment pipeline with minimal privilege escalation:
- **Stage 1**: Pre-Deploy (git operations, validation)
- **Stage 2**: Deploy (docker operations only)  
- **Stage 3**: Post-Deploy (application setup)

## VPS Setup Instructions

### 1. Create GitHub Actions User
```bash
# On VPS as root/sudo user
sudo adduser github-actions
sudo chown -R github-actions:github-actions /opt/surf-analytics/

# Test user access
sudo -u github-actions ls -la /opt/surf-analytics/
```

### 2. Create Deployment Scripts

#### Pre-Deploy Script (`scripts/pre-deploy.sh`)
- Git operations (fetch, checkout)
- File validation
- Build preparation
- **Runs as**: github-actions user (no sudo)

#### Production Deploy Script (`/usr/local/bin/deploy-production.sh`)
- Docker compose down/up operations
- Container health checks
- **Runs as**: root via sudo (minimal operations)

#### Post-Deploy Script (`scripts/post-deploy.sh`)  
- Database migrations
- Static file collection
- Periodic tasks setup
- **Runs as**: github-actions user (docker exec commands)

### 3. Configure Sudo Access
```bash
# Create /etc/sudoers.d/github-actions
github-actions ALL=(root) NOPASSWD: /usr/local/bin/deploy-production.sh
```

### 4. SSH Key Setup
```bash
# Generate SSH key locally
ssh-keygen -t ed25519 -C "github-actions@surf-analytics" -f ~/.ssh/github_actions_key

# Copy to VPS
ssh-copy-id -i ~/.ssh/github_actions_key.pub github-actions@YOUR_VPS_IP

# Test connection
ssh -i ~/.ssh/github_actions_key github-actions@YOUR_VPS_IP
```

## GitHub Actions Workflow

### Updated Workflow Structure
```yaml
jobs:
  test:
    # Run tests, linting, docker build test
    
  deploy:
    needs: test
    steps:
    - name: Pre-Deploy Stage
      run: ssh github-actions@vps "/opt/surf-analytics/scripts/pre-deploy.sh v1.0.0"
      
    - name: Deploy Stage  
      run: ssh github-actions@vps "sudo /usr/local/bin/deploy-production.sh v1.0.0"
      
    - name: Post-Deploy Stage
      run: ssh github-actions@vps "/opt/surf-analytics/scripts/post-deploy.sh v1.0.0"
```

## GitHub Repository Secrets

Configure at `https://github.com/USERNAME/surf-analytics/settings/secrets/actions`:

- `VPS_HOST`: Your VPS IP or domain
- `VPS_USER`: `github-actions`
- `VPS_SSH_KEY`: Contents of `~/.ssh/github_actions_key` (private key)
- `VPS_PORT`: `22` (or custom SSH port)

## Usage

### Deploy New Version
```bash
git tag v1.0.0
git push origin v1.0.0
# GitHub Actions automatically runs 3-stage deployment
```

### Manual Stage Testing
```bash
# Test individual stages
ssh github-actions@vps "/opt/surf-analytics/scripts/pre-deploy.sh v1.0.0"
ssh github-actions@vps "sudo /usr/local/bin/deploy-production.sh v1.0.0"  
ssh github-actions@vps "/opt/surf-analytics/scripts/post-deploy.sh v1.0.0"
```

## Security Benefits

- ✅ **Minimal root access** - Only Docker operations need sudo
- ✅ **Principle of least privilege** - Each stage runs with minimum required permissions  
- ✅ **Clear separation** - Git, Docker, and application operations isolated
- ✅ **Focused scripts** - Single purpose, easier to audit and maintain
- ✅ **No docker group membership** - Avoids root-equivalent access risk

## Step-by-Step Testing Implementation

### Phase 1: Pre-Deploy Testing (Current)
**Status**: 🔧 **DEBUGGING PHASE**
- **What**: Only pre-deploy stage runs (git operations, validation)
- **Risk**: Low - no Docker operations, no sudo required
- **Goal**: Validate SSH connection, script execution, git operations

**Testing checklist**:
- [x] SSH connection works with github-actions user
- [x] GitHub secrets configured (VPS_HOST, VPS_USER, VPS_SSH_KEY, VPS_PORT)
- [x] Workflow triggered successfully with test tag `v0.1.0-test`
- [x] Plain SSH approach working (no more appleboy dependency)
- [ ] Pre-deploy script execution (currently has errors - debug tomorrow)
- [ ] Git fetch and checkout operations work
- [ ] File validation passes

**Current Issues to Debug**:
- ❌ Pre-deploy stage has errors (check GitHub Actions logs)
- 🔍 Need to investigate script execution or path issues

### Phase 2: Deploy Stage Testing (Next)
**Status**: ⏳ **Commented out until Phase 1 passes**
- **What**: Add Docker operations with sudo permissions
- **Risk**: Medium - requires sudo configuration
- **Goal**: Test container lifecycle management

### Phase 3: Full Workflow (Final)
**Status**: ⏳ **All stages enabled**
- **What**: Complete 3-stage deployment
- **Risk**: Full production deployment
- **Goal**: End-to-end automated deployment

## Current Workflow Status
```yaml
# ✅ ACTIVE: Pre-deploy stage only
- name: Pre-Deploy Stage (Testing Phase)

# 🔒 DISABLED: Deploy and post-deploy stages commented out
# - name: Deploy Stage
# - name: Post-Deploy Stage
```

## Testing Steps

### Step 1: Test Pre-Deploy Stage ✅ TRIGGERED
```bash
# ✅ COMPLETED: Created and pushed test tag
git tag v0.1.0-test
git push origin v0.1.0-test

# ✅ COMPLETED: Workflow triggered successfully
# ❌ DEBUGGING: Pre-deploy stage has errors - check logs tomorrow
```

**Tomorrow's Debugging Steps**:
1. **Check GitHub Actions logs** for specific error messages
2. **Verify VPS file permissions** - ensure scripts directory exists with correct permissions
3. **Test script manually** via SSH to isolate the issue:
   ```bash
   ssh -i ~/.ssh/github_actions_surf github-actions@85.215.144.188
   ls -la /opt/surf-analytics/scripts/
   /opt/surf-analytics/scripts/pre-deploy.sh v0.1.0-test
   ```
4. **Fix identified issues** and re-test with new tag

### Step 2: Enable Deploy Stage (After Step 1 passes)
1. Uncomment Deploy Stage in workflow
2. Configure sudo permissions on VPS
3. Test with another tag

### Step 3: Enable Full Workflow (After Step 2 passes)
1. Uncomment Post-Deploy Stage
2. Test complete deployment workflow

## Timeline
- **Phase 1 Testing**: 30-45 min
- **Phase 2 Testing**: 30-45 min  
- **Phase 3 Complete**: 15-30 min

**Total**: ~2 hours (with safe, incremental testing)