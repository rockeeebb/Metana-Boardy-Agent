# Google Gemini API Setup (Free!)

Gemini offers a generous free tier perfect for MVP testing. Here's how to get started:

## Step 1: Get Your Free API Key

1. Go to [Google AI Studio](https://aistudio.google.com/apikey)
2. Sign in with your Google account
3. Click **"Create API Key"**
4. Select or create a Google Cloud project (or use default)
5. Copy your API key

## Step 2: Add to .env File

Add this line to your `.env` file:

```
GEMINI_API_KEY=your_api_key_here
AI_PROVIDER=gemini
```

## Step 3: That's It!

The script will automatically use Gemini when `AI_PROVIDER=gemini` is set.

## Free Tier Limits

- **15 requests per minute**
- **1,500 requests per day**
- Perfect for testing and small batches!

## Switching Between Providers

To switch between Gemini and OpenAI, just change `AI_PROVIDER` in your `.env`:

```bash
# Use Gemini (free)
AI_PROVIDER=gemini
GEMINI_API_KEY=your_key

# Use OpenAI (paid)
AI_PROVIDER=openai
OPENAI_API_KEY=your_key
```

## Troubleshooting

- **"API key not found"**: Make sure `GEMINI_API_KEY` is in your `.env` file
- **"Rate limit exceeded"**: You've hit the 15/minute limit. The script includes delays, but if processing many contacts, you may need to wait or switch to OpenAI
- **"Invalid API key"**: Double-check you copied the full key from Google AI Studio

