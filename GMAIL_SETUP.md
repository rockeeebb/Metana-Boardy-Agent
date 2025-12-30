# Gmail API Setup Instructions

Follow these steps to set up Gmail API authentication for the Reactivation Agent.

## Step 1: Create a Google Cloud Project

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Click on the project dropdown at the top
3. Click "New Project"
4. Enter a project name (e.g., "Metana Reactivation Agent")
5. Click "Create"

## Step 2: Enable Gmail API

1. In your Google Cloud project, go to "APIs & Services" > "Library"
2. Search for "Gmail API"
3. Click on "Gmail API"
4. Click "Enable"

## Step 3: Create OAuth 2.0 Credentials

1. Go to "APIs & Services" > "Credentials"
2. Click "Create Credentials" > "OAuth client ID"
3. If prompted, configure the OAuth consent screen first:
   - Choose "External" (unless you have a Google Workspace account)
   - Fill in the required fields:
     - App name: "Metana Reactivation Agent"
     - User support email: Your email
     - Developer contact: Your email
   - Click "Save and Continue"
   - Add scopes (if needed):
     - `https://www.googleapis.com/auth/gmail.send`
     - `https://www.googleapis.com/auth/gmail.compose`
   - Click "Save and Continue"
   - Add test users (your email address) if in testing mode
   - Click "Save and Continue"
   - Click "Back to Dashboard"

4. Now create the OAuth client ID:
   - Application type: "Desktop app"
   - Name: "Metana Reactivation Agent"
   - Click "Create"

5. Download the credentials:
   - Click the download button (⬇️) next to your newly created OAuth client
   - Save the file as `credentials.json` in the project directory (`/Users/raqeeb/Desktop/Metana Boardy Agent/`)

## Step 4: First-Time Authentication

1. Run the script for the first time:
   ```bash
   python main.py
   ```

2. A browser window will open asking you to sign in with your Google account
3. Sign in with the Gmail account you want to send emails from
4. Click "Allow" to grant permissions
5. A `token.json` file will be created automatically - this stores your authentication

## Step 5: Verify Setup

- The script should now be able to send emails through your Gmail account
- Check that both `credentials.json` and `token.json` are in your project directory
- The `token.json` file will be used for future runs (you won't need to authenticate again unless the token expires)

## Important Notes

- **Security**: Never commit `credentials.json` or `token.json` to git (they're already in `.gitignore`)
- **Token Refresh**: The token will automatically refresh when needed
- **Rate Limits**: Gmail has daily sending limits (typically 500 emails/day for regular accounts)
- **Test Mode**: Use `TEST_MODE=true` and `TEST_EMAIL=your-email@gmail.com` in `.env` to test without sending to real leads

## Troubleshooting

- **"Credentials file not found"**: Make sure `credentials.json` is in the project root directory
- **"Access denied"**: Make sure you've enabled Gmail API and created OAuth credentials
- **"Token expired"**: Delete `token.json` and run the script again to re-authenticate
- **"Quota exceeded"**: You've hit Gmail's daily sending limit. Wait 24 hours or use a different account

