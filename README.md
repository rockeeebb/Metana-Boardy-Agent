# Metana Reactivation Agent

A Python script that fetches "dead" leads from HubSpot, generates personalized reactivation emails using OpenAI GPT-4o, and sends them via Gmail API.

## Features

- 🔍 Fetches leads from HubSpot matching reactivation criteria
- 📝 Extracts all notes, call transcripts, and deal information
- 🤖 Generates hyper-personalized emails using **OpenAI GPT-4o** or **Google Gemini** (your choice!)
- 📧 Sends emails via Gmail API with batching and delays
- 🔄 Automatic retry and draft saving on failure
- 🧪 Test mode for safe testing
- 📊 Comprehensive logging and result tracking
- 💰 **Gemini has a free tier** - perfect for MVP testing!

## Setup

### 1. Install Dependencies

```bash
# Create virtual environment (recommended)
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install packages
pip install -r requirements.txt
```

### 2. Configure Environment Variables

1. Copy `env.example` to `.env`:
   ```bash
   cp env.example .env
   ```

2. Edit `.env` and add your API keys:
   - `HUBSPOT_ACCESS_TOKEN`: Already provided
   - `AI_PROVIDER`: Choose `'gemini'` (free!) or `'openai'` (default: gemini)
   - **If using Gemini**: `GEMINI_API_KEY` - Get free key from [Google AI Studio](https://aistudio.google.com/apikey)
   - **If using OpenAI**: `OPENAI_API_KEY` - Your OpenAI API key
   - `TEST_EMAIL`: Your email for testing (optional)
   - `MAX_EMAILS_PER_RUN`: Start with 10 (default)
   - `EMAIL_DELAY_SECONDS`: 5 seconds between emails (default)

### 3. Set Up Gmail API

Follow the detailed instructions in [GMAIL_SETUP.md](GMAIL_SETUP.md) to:
1. Create a Google Cloud project
2. Enable Gmail API
3. Create OAuth credentials
4. Download `credentials.json` to the project directory

### 4. First Run

```bash
# Test mode (sends to your test email)
TEST_MODE=true TEST_EMAIL=your-email@gmail.com python main.py

# Dry run (generates emails but doesn't send)
DRY_RUN=true python main.py

# Production run (sends real emails)
python main.py
```

## Configuration

### Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `HUBSPOT_ACCESS_TOKEN` | HubSpot API access token | Required |
| `AI_PROVIDER` | AI provider: `'gemini'` or `'openai'` | `'gemini'` |
| `GEMINI_API_KEY` | Google Gemini API key (if using Gemini) | Required if Gemini |
| `OPENAI_API_KEY` | OpenAI API key (if using OpenAI) | Required if OpenAI |
| `TEST_MODE` | Send emails to test address | `false` |
| `TEST_EMAIL` | Email address for testing | - |
| `MAX_EMAILS_PER_RUN` | Maximum emails to send per run | `10` |
| `EMAIL_DELAY_SECONDS` | Delay between emails (seconds) | `5` |
| `DRY_RUN` | Generate emails without sending | `false` |
| `MAX_CONTACTS_TO_PROCESS` | Limit contacts to process | - |

### Contact Selection Criteria

The script finds contacts where:
- `lifecyclestage` is 'lead' or 'opportunity'
- AND (`closed_lost_reason` is NOT NULL OR `hs_last_sales_activity_timestamp` > 30 days ago)

## Usage

### Basic Usage

```bash
python main.py
```

### Test Mode

Send all emails to your test address instead of real leads:

```bash
TEST_MODE=true TEST_EMAIL=your-email@gmail.com python main.py
```

### Dry Run

Generate emails without sending:

```bash
DRY_RUN=true python main.py
```

### Limit Contacts

Process only first 5 contacts:

```bash
MAX_CONTACTS_TO_PROCESS=5 python main.py
```

## Output

- **Console**: Real-time progress and logs
- **reactivation_agent.log**: Detailed log file
- **results_TIMESTAMP.json**: JSON file with all processing results

## Email Format

Generated emails include:
- **Subject**: Casual, 2-3 words (e.g., "Thinking of you")
- **Body**: Personalized based on:
  - Personal hooks from notes (e.g., mentioned competitor, career goals)
  - Dream outcomes (remote work, high salary, etc.)
  - Job guarantee mention
  - Call to action for 5-minute chat
- **Signature**: "By Raqeeb Ameen, Assistant Head of Admissions Team of Metana"

## Error Handling

- **Retry Logic**: Failed emails are retried once automatically
- **Draft Saving**: If retry fails, email is saved as draft in Gmail
- **Logging**: All errors are logged to console and log file
- **Continue on Error**: One failed contact doesn't stop the entire process

## AI Provider Comparison

### Google Gemini (Recommended for MVP)
- ✅ **Free tier available** - 15 requests/minute, 1,500 requests/day
- ✅ Fast response times
- ✅ Good quality for email personalization
- ✅ Integrates well with Gmail (same ecosystem)
- Get API key: [Google AI Studio](https://aistudio.google.com/apikey)

### OpenAI GPT-4o
- ✅ Excellent quality and personalization
- ✅ More established, widely used
- ❌ Costs money per API call
- ❌ More expensive for high volume

**Recommendation**: Start with Gemini (free tier), switch to OpenAI if you need higher quality or hit rate limits.

## Rate Limits

- **Gmail**: ~500 emails/day for regular accounts
- **Gemini**: 15 requests/minute, 1,500 requests/day (free tier)
- **OpenAI**: Check your API tier limits
- **HubSpot**: 100 requests/10 seconds (script includes delays)

## Troubleshooting

### Gmail Authentication Issues

- Make sure `credentials.json` is in the project root
- Delete `token.json` and re-authenticate if token expires
- Check that Gmail API is enabled in Google Cloud Console

### No Contacts Found

- Verify HubSpot access token is correct
- Check that contacts match the selection criteria
- Review HubSpot API permissions

### Email Sending Fails

- Check Gmail daily sending limits
- Verify OAuth scopes include `gmail.send` and `gmail.compose`
- Check internet connection

## Files

- `main.py`: Main script
- `requirements.txt`: Python dependencies
- `env.example`: Environment variables template
- `GMAIL_SETUP.md`: Gmail API setup instructions
- `.gitignore`: Git ignore rules
- `credentials.json`: Gmail OAuth credentials (not in git)
- `token.json`: Gmail authentication token (not in git)
- `reactivation_agent.log`: Log file
- `results_*.json`: Processing results

## Security Notes

- Never commit `.env`, `credentials.json`, or `token.json` to git
- Keep your API keys secure
- Use test mode when testing
- Start with small batches (10 emails) before scaling up

## Support

For issues or questions, check the logs in `reactivation_agent.log` or review the error messages in the console output.

