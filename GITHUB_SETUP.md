# GitHub Push Setup Guide

## Option 1: Using Personal Access Token (HTTPS) - Easiest

### Step 1: Create a Personal Access Token

1. Go to: https://github.com/settings/tokens
2. Click **"Generate new token"** → **"Generate new token (classic)"**
3. Give it a name: `Metana Boardy Agent`
4. Select scope: **`repo`** (full control of private repositories)
5. Click **"Generate token"**
6. **Copy the token immediately** (you won't see it again!)

### Step 2: Push Using Token

When you push, use your GitHub username and the token as password:

```bash
git push origin main
```

When prompted:
- **Username**: `rockeeebb`
- **Password**: `paste_your_token_here` (not your GitHub password!)

### Step 3: Save Credentials (Optional)

To avoid entering token every time:

**macOS:**
```bash
git config --global credential.helper osxkeychain
```

**Linux:**
```bash
git config --global credential.helper store
```

Then push once with your token, and it will be saved.

---

## Option 2: Using SSH Keys - More Secure

### Step 1: Check for Existing SSH Keys

```bash
ls -al ~/.ssh
```

Look for `id_rsa.pub` or `id_ed25519.pub`

### Step 2: Generate SSH Key (if needed)

```bash
ssh-keygen -t ed25519 -C "your_email@example.com"
```

Press Enter to accept default location. Optionally set a passphrase.

### Step 3: Add SSH Key to GitHub

1. Copy your public key:
   ```bash
   cat ~/.ssh/id_ed25519.pub
   ```
   (or `cat ~/.ssh/id_rsa.pub` if you used RSA)

2. Go to: https://github.com/settings/keys
3. Click **"New SSH key"**
4. Paste your key and save

### Step 4: Test SSH Connection

```bash
ssh -T git@github.com
```

You should see: `Hi rockeeebb! You've successfully authenticated...`

### Step 5: Switch Remote to SSH

```bash
git remote set-url origin git@github.com:rockeeebb/Metana-Boardy-Agent.git
```

### Step 6: Push

```bash
git push origin main
```

---

## Troubleshooting

### "Permission denied (publickey)"
- Make sure your SSH key is added to GitHub
- Test with: `ssh -T git@github.com`

### "403 Forbidden" with HTTPS
- Make sure you're using a Personal Access Token, not your password
- Token must have `repo` scope
- Check token hasn't expired

### "Repository not found"
- Make sure the repository exists: https://github.com/rockeeebb/Metana-Boardy-Agent
- Check you have write access to the repository

