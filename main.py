"""
Reactivation Agent for Metana CRM
Fetches dead leads from HubSpot, generates personalized emails using OpenAI,
and sends them via Gmail API.
"""

import os
import json
import time
import logging
import base64
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from dotenv import load_dotenv
import requests
from openai import OpenAI
import google.generativeai as genai
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('reactivation_agent.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Configuration
HUBSPOT_ACCESS_TOKEN = os.getenv('HUBSPOT_ACCESS_TOKEN')
OPENAI_API_KEY = os.getenv('OPENAI_API_KEY')
GEMINI_API_KEY = os.getenv('GEMINI_API_KEY')
AI_PROVIDER = os.getenv('AI_PROVIDER', 'gemini').lower()  # 'openai' or 'gemini'
DRY_RUN = os.getenv('DRY_RUN', 'false').lower() == 'true'
TEST_MODE = os.getenv('TEST_MODE', 'false').lower() == 'true'
TEST_EMAIL = os.getenv('TEST_EMAIL', '')  # Send test emails to this address
MAX_EMAILS_PER_RUN = int(os.getenv('MAX_EMAILS_PER_RUN', '10'))  # Start with 10 emails
EMAIL_DELAY_SECONDS = int(os.getenv('EMAIL_DELAY_SECONDS', '5'))  # 5 seconds between emails
MAX_CONTACTS = os.getenv('MAX_CONTACTS_TO_PROCESS')
MAX_CONTACTS = int(MAX_CONTACTS) if MAX_CONTACTS and MAX_CONTACTS.isdigit() else None

# Gmail API Scopes
SCOPES = ['https://www.googleapis.com/auth/gmail.send', 'https://www.googleapis.com/auth/gmail.compose']

# API Base URLs
HUBSPOT_BASE_URL = 'https://api.hubapi.com'


class HubSpotClient:
    """Client for interacting with HubSpot API"""
    
    def __init__(self, access_token: str):
        self.access_token = access_token
        self.headers = {
            'Authorization': f'Bearer {access_token}',
            'Content-Type': 'application/json'
        }
    
    def search_contacts(self) -> List[Dict]:
        """
        Search for contacts matching reactivation criteria:
        - lifecyclestage is 'lead' or 'opportunity'
        - closed_lost_reason is NOT NULL OR hs_last_sales_activity_timestamp > 30 days ago
        """
        logger.info("Searching for contacts matching reactivation criteria...")
        
        # Calculate date 30 days ago
        thirty_days_ago = (datetime.now() - timedelta(days=30)).isoformat()
        
        # Build search query
        # We'll search for contacts with lifecyclestage = 'lead' or 'opportunity'
        # Then filter by closed_lost_reason or last activity
        
        all_contacts = []
        
        # Search for leads
        leads = self._search_contacts_by_lifecycle('lead', thirty_days_ago)
        all_contacts.extend(leads)
        
        # Search for opportunities
        opportunities = self._search_contacts_by_lifecycle('opportunity', thirty_days_ago)
        all_contacts.extend(opportunities)
        
        # Remove duplicates based on contact ID
        seen_ids = set()
        unique_contacts = []
        for contact in all_contacts:
            contact_id = contact.get('id')
            if contact_id and contact_id not in seen_ids:
                seen_ids.add(contact_id)
                unique_contacts.append(contact)
        
        logger.info(f"Found {len(unique_contacts)} unique contacts matching criteria")
        return unique_contacts
    
    def _search_contacts_by_lifecycle(self, lifecycle_stage: str, thirty_days_ago: str) -> List[Dict]:
        """Search contacts by lifecycle stage"""
        contacts = []
        after = None
        
        while True:
            # Build filter groups
            filter_groups = [{
                "filters": [
                    {
                        "propertyName": "lifecyclestage",
                        "operator": "EQ",
                        "value": lifecycle_stage
                    },
                    {
                        "propertyName": "closed_lost_reason",
                        "operator": "HAS_PROPERTY"
                    }
                ]
            }, {
                "filters": [
                    {
                        "propertyName": "lifecyclestage",
                        "operator": "EQ",
                        "value": lifecycle_stage
                    },
                    {
                        "propertyName": "hs_last_sales_activity_timestamp",
                        "operator": "LT",
                        "value": thirty_days_ago
                    }
                ]
            }]
            
            payload = {
                "filterGroups": filter_groups,
                "properties": [
                    "firstname", "lastname", "email", "lifecyclestage",
                    "closed_lost_reason", "hs_last_sales_activity_timestamp"
                ],
                "limit": 100
            }
            
            if after:
                payload["after"] = after
            
            try:
                response = requests.post(
                    f"{HUBSPOT_BASE_URL}/crm/v3/objects/contacts/search",
                    headers=self.headers,
                    json=payload
                )
                response.raise_for_status()
                data = response.json()
                
                contacts.extend(data.get('results', []))
                
                # Check for pagination
                paging = data.get('paging')
                if paging and paging.get('next'):
                    after = paging['next']['after']
                else:
                    break
                    
                time.sleep(0.5)  # Rate limiting
                
            except requests.exceptions.RequestException as e:
                logger.error(f"Error searching contacts: {e}")
                break
        
        return contacts
    
    def get_contact_details(self, contact_id: str) -> Dict:
        """Get full contact details"""
        try:
            response = requests.get(
                f"{HUBSPOT_BASE_URL}/crm/v3/objects/contacts/{contact_id}",
                headers=self.headers,
                params={
                    "properties": "all"
                }
            )
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            logger.error(f"Error fetching contact {contact_id}: {e}")
            return {}
    
    def get_associated_deals(self, contact_id: str) -> List[Dict]:
        """Get all deals associated with a contact"""
        try:
            response = requests.get(
                f"{HUBSPOT_BASE_URL}/crm/v4/objects/contacts/{contact_id}/associations/deals",
                headers=self.headers
            )
            response.raise_for_status()
            data = response.json()
            deal_ids = [result['toObjectId'] for result in data.get('results', [])]
            
            deals = []
            for deal_id in deal_ids:
                deal = self.get_deal_details(deal_id)
                if deal:
                    deals.append(deal)
            
            return deals
        except requests.exceptions.RequestException as e:
            logger.error(f"Error fetching deals for contact {contact_id}: {e}")
            return []
    
    def get_deal_details(self, deal_id: str) -> Dict:
        """Get full deal details"""
        try:
            response = requests.get(
                f"{HUBSPOT_BASE_URL}/crm/v3/objects/deals/{deal_id}",
                headers=self.headers,
                params={
                    "properties": "all"
                }
            )
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            logger.error(f"Error fetching deal {deal_id}: {e}")
            return {}
    
    def get_all_notes(self, contact_id: str, deal_ids: List[str] = None) -> List[Dict]:
        """Get all notes associated with a contact and their deals"""
        all_notes = []
        
        # Get notes associated with contact
        contact_notes = self._get_notes_for_object('contacts', contact_id)
        all_notes.extend(contact_notes)
        
        # Get notes associated with deals
        if deal_ids:
            for deal_id in deal_ids:
                deal_notes = self._get_notes_for_object('deals', deal_id)
                all_notes.extend(deal_notes)
        
        # Sort by creation date (most recent first)
        all_notes.sort(key=lambda x: x.get('createdAt', ''), reverse=True)
        
        return all_notes
    
    def _get_notes_for_object(self, object_type: str, object_id: str) -> List[Dict]:
        """Get notes associated with an object (contact or deal)"""
        notes = []
        
        try:
            # First, get associations to notes
            response = requests.get(
                f"{HUBSPOT_BASE_URL}/crm/v4/objects/{object_type}/{object_id}/associations/notes",
                headers=self.headers
            )
            response.raise_for_status()
            data = response.json()
            note_ids = [result['toObjectId'] for result in data.get('results', [])]
            
            # Fetch each note's details
            for note_id in note_ids:
                note = self._get_note_details(note_id)
                if note:
                    notes.append(note)
            
        except requests.exceptions.RequestException as e:
            logger.error(f"Error fetching notes for {object_type} {object_id}: {e}")
        
        return notes
    
    def _get_note_details(self, note_id: str) -> Dict:
        """Get full note details"""
        try:
            response = requests.get(
                f"{HUBSPOT_BASE_URL}/crm/v3/objects/notes/{note_id}",
                headers=self.headers,
                params={
                    "properties": "all"
                }
            )
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            logger.error(f"Error fetching note {note_id}: {e}")
            return {}


class OpenAIClient:
    """Client for interacting with OpenAI API"""
    
    def __init__(self, api_key: str):
        self.client = OpenAI(api_key=api_key)
    
    def generate_email(self, contact_data: Dict, deal_data: List[Dict], notes: List[Dict]) -> Dict:
        """Generate personalized email using OpenAI"""
        
        # Build context from all data
        context = self._build_context(contact_data, deal_data, notes)
        
        system_prompt = """You are a Senior Admissions Advisor at Metana (a Coding Bootcamp).
Your goal is to re-engage a lead who didn't buy previously.

**Metana Product Context:**
- We offer a Job Guarantee: Land a job in 6 months or full refund.
- We target a $50k+ salary for grads.
- Tracks: Web3 Solidity, Full-Stack SE, Cybersecurity.

**Task:**
1. Analyze all the provided data to find their 'Personal Hook' (e.g., they hate their retail job, they want to move to Canada, they have a wife named Sarah, they mentioned a competitor).
2. Determine their 'Dream Outcome' (e.g., Remote work, High salary, Career change).
3. Write a personalized email draft:
   - Subject: Casual, 2-3 words (e.g. "Thinking of you", "Your goal", "Quick question").
   - Opening: Mention the 'Personal Hook' to prove we listened and remember them.
   - Bridge: Acknowledge they didn't join last time, but mention the 'Job Guarantee' reduces their risk.
   - Ask: "Do you have 5 mins to chat with a Career Advisor about the right pathway?"
4. If they mentioned a competitor, ask about their experience with that competitor and whether they landed a job over $50k USD.
5. Keep the email concise but warm and personal - not too long, not too short. Make it readable and engaging.

**Output Format (JSON):**
{
  "subject_line": "...",
  "email_body": "..."
}"""
        
        user_prompt = f"""Contact Information:
{json.dumps(contact_data, indent=2)}

Deal Information:
{json.dumps(deal_data, indent=2)}

All Notes and Transcripts:
{json.dumps(notes, indent=2)}

Context Summary:
{context}

Generate a personalized reactivation email for this lead."""
        
        try:
            response = self.client.chat.completions.create(
                model="gpt-4o",
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                response_format={"type": "json_object"},
                temperature=0.7
            )
            
            result = json.loads(response.choices[0].message.content)
            return result
            
        except Exception as e:
            logger.error(f"Error generating email with OpenAI: {e}")
            return {
                "subject_line": "Thinking of you",
                "email_body": "Hi there,\n\nWe noticed you were interested in Metana's coding bootcamp. We'd love to reconnect and see if we can help you achieve your career goals.\n\nDo you have 5 mins to chat with a Career Advisor?\n\nBest,\nMetana Team"
            }
    
    def _build_context(self, contact_data: Dict, deal_data: List[Dict], notes: List[Dict]) -> str:
        """Build a summary context from all data"""
        context_parts = []
        
        # Contact info
        props = contact_data.get('properties', {})
        context_parts.append(f"Contact: {props.get('firstname', '')} {props.get('lastname', '')}")
        context_parts.append(f"Email: {props.get('email', 'N/A')}")
        context_parts.append(f"Lifecycle Stage: {props.get('lifecyclestage', 'N/A')}")
        context_parts.append(f"Closed Lost Reason: {props.get('closed_lost_reason', 'N/A')}")
        
        # Deal info
        if deal_data:
            context_parts.append(f"\nDeals: {len(deal_data)} deal(s) found")
            for deal in deal_data:
                deal_props = deal.get('properties', {})
                context_parts.append(f"- Deal: {deal_props.get('dealname', 'N/A')}")
                context_parts.append(f"  Stage: {deal_props.get('dealstage', 'N/A')}")
                context_parts.append(f"  Amount: {deal_props.get('amount', 'N/A')}")
        
        # Notes summary
        if notes:
            context_parts.append(f"\nNotes: {len(notes)} note(s) found")
            for note in notes[:10]:  # Summarize first 10 notes
                note_props = note.get('properties', {})
                note_body = note_props.get('hs_note_body', '')
                if note_body:
                    # Truncate long notes
                    preview = note_body[:200] + "..." if len(note_body) > 200 else note_body
                    context_parts.append(f"- {preview}")
        
        return "\n".join(context_parts)


class GeminiClient:
    """Client for interacting with Google Gemini API"""
    
    def __init__(self, api_key: str):
        genai.configure(api_key=api_key)
        self.model = genai.GenerativeModel('gemini-1.5-flash')  # Fast and free tier friendly
    
    def generate_email(self, contact_data: Dict, deal_data: List[Dict], notes: List[Dict]) -> Dict:
        """Generate personalized email using Google Gemini"""
        
        # Build context from all data
        context = self._build_context(contact_data, deal_data, notes)
        
        prompt = """You are a Senior Admissions Advisor at Metana (a Coding Bootcamp).
Your goal is to re-engage a lead who didn't buy previously.

**Metana Product Context:**
- We offer a Job Guarantee: Land a job in 6 months or full refund.
- We target a $50k+ salary for grads.
- Tracks: Web3 Solidity, Full-Stack SE, Cybersecurity.

**Task:**
1. Analyze all the provided data to find their 'Personal Hook' (e.g., they hate their retail job, they want to move to Canada, they have a wife named Sarah, they mentioned a competitor).
2. Determine their 'Dream Outcome' (e.g., Remote work, High salary, Career change).
3. Write a personalized email draft:
   - Subject: Casual, 2-3 words (e.g. "Thinking of you", "Your goal", "Quick question").
   - Opening: Mention the 'Personal Hook' to prove we listened and remember them.
   - Bridge: Acknowledge they didn't join last time, but mention the 'Job Guarantee' reduces their risk.
   - Ask: "Do you have 5 mins to chat with a Career Advisor about the right pathway?"
4. If they mentioned a competitor, ask about their experience with that competitor and whether they landed a job over $50k USD.
5. Keep the email concise but warm and personal - not too long, not too short. Make it readable and engaging.

**IMPORTANT: You MUST respond with ONLY valid JSON in this exact format:**
{
  "subject_line": "...",
  "email_body": "..."
}

Contact Information:
{contact_data}

Deal Information:
{deal_data}

All Notes and Transcripts:
{notes}

Context Summary:
{context}

Generate a personalized reactivation email for this lead. Respond with ONLY the JSON object, no other text.""".format(
            contact_data=json.dumps(contact_data, indent=2),
            deal_data=json.dumps(deal_data, indent=2),
            notes=json.dumps(notes, indent=2),
            context=context
        )
        
        try:
            response = self.model.generate_content(
                prompt,
                generation_config={
                    "temperature": 0.7,
                    "response_mime_type": "application/json"
                }
            )
            
            # Parse JSON response
            result = json.loads(response.text)
            return result
            
        except json.JSONDecodeError as e:
            logger.error(f"Error parsing Gemini JSON response: {e}")
            logger.error(f"Response text: {response.text if 'response' in locals() else 'No response'}")
            # Try to extract JSON from response if it's wrapped in markdown
            try:
                text = response.text if 'response' in locals() else ''
                # Remove markdown code blocks if present
                text = text.replace('```json', '').replace('```', '').strip()
                result = json.loads(text)
                return result
            except:
                pass
        except Exception as e:
            logger.error(f"Error generating email with Gemini: {e}")
        
        # Fallback
        return {
            "subject_line": "Thinking of you",
            "email_body": "Hi there,\n\nWe noticed you were interested in Metana's coding bootcamp. We'd love to reconnect and see if we can help you achieve your career goals.\n\nDo you have 5 mins to chat with a Career Advisor?\n\nBest,\nMetana Team"
        }
    
    def _build_context(self, contact_data: Dict, deal_data: List[Dict], notes: List[Dict]) -> str:
        """Build a summary context from all data"""
        context_parts = []
        
        # Contact info
        props = contact_data.get('properties', {})
        context_parts.append(f"Contact: {props.get('firstname', '')} {props.get('lastname', '')}")
        context_parts.append(f"Email: {props.get('email', 'N/A')}")
        context_parts.append(f"Lifecycle Stage: {props.get('lifecyclestage', 'N/A')}")
        context_parts.append(f"Closed Lost Reason: {props.get('closed_lost_reason', 'N/A')}")
        
        # Deal info
        if deal_data:
            context_parts.append(f"\nDeals: {len(deal_data)} deal(s) found")
            for deal in deal_data:
                deal_props = deal.get('properties', {})
                context_parts.append(f"- Deal: {deal_props.get('dealname', 'N/A')}")
                context_parts.append(f"  Stage: {deal_props.get('dealstage', 'N/A')}")
                context_parts.append(f"  Amount: {deal_props.get('amount', 'N/A')}")
        
        # Notes summary
        if notes:
            context_parts.append(f"\nNotes: {len(notes)} note(s) found")
            for note in notes[:10]:  # Summarize first 10 notes
                note_props = note.get('properties', {})
                note_body = note_props.get('hs_note_body', '')
                if note_body:
                    # Truncate long notes
                    preview = note_body[:200] + "..." if len(note_body) > 200 else note_body
                    context_parts.append(f"- {preview}")
        
        return "\n".join(context_parts)


class GmailClient:
    """Client for interacting with Gmail API"""
    
    def __init__(self, credentials_file: str = 'credentials.json', token_file: str = 'token.json'):
        self.credentials_file = credentials_file
        self.token_file = token_file
        self.service = None
        self._authenticate()
    
    def _authenticate(self):
        """Authenticate and create Gmail API service"""
        creds = None
        
        # Load existing token
        if os.path.exists(self.token_file):
            try:
                creds = Credentials.from_authorized_user_file(self.token_file, SCOPES)
            except Exception as e:
                logger.warning(f"Error loading token: {e}")
        
        # If there are no (valid) credentials available, let the user log in
        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                try:
                    creds.refresh(Request())
                except Exception as e:
                    logger.error(f"Error refreshing token: {e}")
                    logger.error("Please re-authenticate by deleting token.json and running again")
                    raise
            else:
                if not os.path.exists(self.credentials_file):
                    logger.error(f"Credentials file '{self.credentials_file}' not found!")
                    logger.error("Please follow the setup instructions to create credentials.json")
                    raise FileNotFoundError(f"Credentials file not found: {self.credentials_file}")
                
                flow = InstalledAppFlow.from_client_secrets_file(
                    self.credentials_file, SCOPES)
                creds = flow.run_local_server(port=0)
            
            # Save the credentials for the next run
            with open(self.token_file, 'w') as token:
                token.write(creds.to_json())
        
        self.service = build('gmail', 'v1', credentials=creds)
        logger.info("Gmail API authenticated successfully")
    
    def send_email(self, to_email: str, subject: str, body: str, from_name: str = "Raqeeb Ameen") -> bool:
        """Send an email via Gmail API"""
        
        if DRY_RUN:
            logger.info(f"[DRY RUN] Would send email to: {to_email}")
            logger.info(f"  Subject: {subject}")
            return True
        
        try:
            # Create message
            message = MIMEMultipart()
            message['To'] = to_email
            message['From'] = f"{from_name} <{self._get_user_email()}>"
            message['Subject'] = subject
            
            # Add signature
            full_body = f"{body}\n\n---\nBy {from_name}\nAssistant Head of Admissions Team of Metana"
            
            message.attach(MIMEText(full_body, 'plain'))
            
            # Encode message
            raw_message = base64.urlsafe_b64encode(message.as_bytes()).decode('utf-8')
            
            # Send message
            send_message = {'raw': raw_message}
            sent_message = self.service.users().messages().send(
                userId='me', body=send_message).execute()
            
            logger.info(f"  ✓ Email sent successfully (Message ID: {sent_message.get('id')})")
            return True
            
        except HttpError as error:
            logger.error(f"  ✗ Error sending email: {error}")
            return False
        except Exception as e:
            logger.error(f"  ✗ Unexpected error sending email: {e}")
            return False
    
    def save_draft(self, to_email: str, subject: str, body: str, from_name: str = "Raqeeb Ameen") -> bool:
        """Save email as draft in Gmail"""
        try:
            # Create message
            message = MIMEMultipart()
            message['To'] = to_email
            message['From'] = f"{from_name} <{self._get_user_email()}>"
            message['Subject'] = subject
            
            # Add signature
            full_body = f"{body}\n\n---\nBy {from_name}\nAssistant Head of Admissions Team of Metana"
            
            message.attach(MIMEText(full_body, 'plain'))
            
            # Encode message
            raw_message = base64.urlsafe_b64encode(message.as_bytes()).decode('utf-8')
            
            # Create draft
            draft = {
                'message': {
                    'raw': raw_message
                }
            }
            
            created_draft = self.service.users().drafts().create(
                userId='me', body=draft).execute()
            
            logger.info(f"  ✓ Draft saved successfully (Draft ID: {created_draft.get('id')})")
            return True
            
        except HttpError as error:
            logger.error(f"  ✗ Error saving draft: {error}")
            return False
        except Exception as e:
            logger.error(f"  ✗ Unexpected error saving draft: {e}")
            return False
    
    def _get_user_email(self) -> str:
        """Get the authenticated user's email address"""
        try:
            profile = self.service.users().getProfile(userId='me').execute()
            return profile.get('emailAddress', '')
        except Exception as e:
            logger.warning(f"Could not get user email: {e}")
            return ''


def process_contact(contact: Dict, hubspot: HubSpotClient, ai_client, gmail: Optional[GmailClient]) -> Dict:
    """Process a single contact: extract data, generate email, send via Gmail"""
    
    contact_id = contact.get('id')
    props = contact.get('properties', {})
    contact_name = f"{props.get('firstname', '')} {props.get('lastname', '')}".strip()
    contact_email = props.get('email', '')
    
    result = {
        'success': False,
        'contact_id': contact_id,
        'contact_name': contact_name,
        'contact_email': contact_email,
        'subject': '',
        'body': '',
        'error': None
    }
    
    if not contact_email:
        logger.warning(f"Skipping contact {contact_id}: No email address")
        result['error'] = 'No email address'
        return result
    
    # In test mode, send to test email instead
    if TEST_MODE and TEST_EMAIL:
        logger.info(f"[TEST MODE] Will send to test email: {TEST_EMAIL} instead of {contact_email}")
        contact_email = TEST_EMAIL
    
    logger.info(f"Processing {contact_name} ({contact_email})...")
    
    try:
        # Get full contact details
        full_contact = hubspot.get_contact_details(contact_id)
        if not full_contact:
            logger.warning(f"Could not fetch full details for contact {contact_id}")
            result['error'] = 'Could not fetch contact details'
            return result
        
        # Get associated deals
        deals = hubspot.get_associated_deals(contact_id)
        deal_ids = [deal.get('id') for deal in deals if deal.get('id')]
        logger.info(f"  Found {len(deals)} deal(s)")
        
        # Get all notes
        notes = hubspot.get_all_notes(contact_id, deal_ids)
        logger.info(f"  Found {len(notes)} note(s)")
        
        if not notes:
            logger.warning(f"  Skipping {contact_name}: No notes found")
            result['error'] = 'No notes found'
            return result
        
        # Generate email using AI
        logger.info(f"  Generating personalized email using {AI_PROVIDER.upper()}...")
        email_content = ai_client.generate_email(full_contact, deals, notes)
        
        subject = email_content.get('subject_line', 'Thinking of you')
        body = email_content.get('email_body', '')
        
        result['subject'] = subject
        result['body'] = body
        
        logger.info(f"  Subject: {subject}")
        logger.info(f"  Email generated successfully")
        
        # Send via Gmail (if configured)
        if gmail:
            # Try to send email
            success = gmail.send_email(contact_email, subject, body)
            
            if not success:
                # Retry once
                logger.info(f"  Retrying to send email...")
                time.sleep(2)
                success = gmail.send_email(contact_email, subject, body)
            
            if not success:
                # Save as draft if sending failed
                logger.warning(f"  Failed to send email, saving as draft...")
                gmail.save_draft(contact_email, subject, body)
                result['error'] = 'Failed to send, saved as draft'
            else:
                result['success'] = True
        else:
            logger.info(f"  [Email generated but not sent - Gmail not configured]")
            result['success'] = True  # Consider it success if we generated the email
        
        return result
        
    except Exception as e:
        logger.error(f"Error processing contact {contact_id}: {e}", exc_info=True)
        result['error'] = str(e)
        return result


def main():
    """Main execution function"""
    
    logger.info("=" * 60)
    logger.info("Metana Reactivation Agent Starting...")
    logger.info("=" * 60)
    
    # Validate environment variables
    if not HUBSPOT_ACCESS_TOKEN:
        logger.error("HUBSPOT_ACCESS_TOKEN not found in environment variables")
        return
    
    # Validate AI provider credentials
    if AI_PROVIDER == 'openai':
        if not OPENAI_API_KEY:
            logger.error("OPENAI_API_KEY not found in environment variables")
            return
        ai_client = OpenAIClient(OPENAI_API_KEY)
        logger.info("Using OpenAI GPT-4o for email generation")
    elif AI_PROVIDER == 'gemini':
        if not GEMINI_API_KEY:
            logger.error("GEMINI_API_KEY not found in environment variables")
            logger.error("Get your free API key from: https://aistudio.google.com/apikey")
            return
        ai_client = GeminiClient(GEMINI_API_KEY)
        logger.info("Using Google Gemini for email generation")
    else:
        logger.error(f"Invalid AI_PROVIDER: {AI_PROVIDER}. Must be 'openai' or 'gemini'")
        return
    
    if DRY_RUN:
        logger.info("⚠️  DRY RUN MODE: No emails will be sent")
    
    if TEST_MODE:
        logger.info(f"🧪  TEST MODE: Emails will be sent to {TEST_EMAIL if TEST_EMAIL else 'test email address'}")
        if not TEST_EMAIL:
            logger.warning("TEST_EMAIL not set in environment variables")
    
    # Initialize clients
    hubspot = HubSpotClient(HUBSPOT_ACCESS_TOKEN)
    
    # Initialize Gmail client
    gmail = None
    try:
        gmail = GmailClient()
    except Exception as e:
        logger.error(f"Failed to initialize Gmail client: {e}")
        if not DRY_RUN:
            logger.error("Cannot proceed without Gmail authentication in non-dry-run mode")
            return
    
    # Search for contacts
    contacts = hubspot.search_contacts()
    
    if not contacts:
        logger.info("No contacts found matching criteria")
        return
    
    # Limit contacts if specified
    if MAX_CONTACTS:
        contacts = contacts[:MAX_CONTACTS]
        logger.info(f"Processing limited to {MAX_CONTACTS} contacts")
    
    # Apply email batch limit
    contacts_to_process = contacts[:MAX_EMAILS_PER_RUN]
    logger.info(f"\nProcessing {len(contacts_to_process)} contact(s) (limited to {MAX_EMAILS_PER_RUN} emails per run)...\n")
    
    # Process each contact
    successful = 0
    failed = 0
    drafts_saved = 0
    results = []
    
    for i, contact in enumerate(contacts_to_process, 1):
        logger.info(f"\n[{i}/{len(contacts_to_process)}]")
        result = process_contact(contact, hubspot, ai_client, gmail)
        results.append(result)
        
        if result['success']:
            successful += 1
        else:
            failed += 1
            if 'draft' in result.get('error', '').lower():
                drafts_saved += 1
        
        # Delay between emails (except for the last one)
        if i < len(contacts_to_process):
            logger.info(f"  Waiting {EMAIL_DELAY_SECONDS} seconds before next email...")
            time.sleep(EMAIL_DELAY_SECONDS)
    
    # Summary
    logger.info("\n" + "=" * 60)
    logger.info("Processing Complete!")
    logger.info(f"Successful: {successful}")
    logger.info(f"Failed: {failed}")
    if drafts_saved > 0:
        logger.info(f"Drafts Saved: {drafts_saved}")
    logger.info(f"Total Processed: {len(contacts_to_process)}")
    logger.info(f"Total Available: {len(contacts)}")
    logger.info("=" * 60)
    
    # Save results to file
    results_file = f"results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(results_file, 'w') as f:
        json.dump(results, f, indent=2)
    logger.info(f"\nResults saved to: {results_file}")


if __name__ == "__main__":
    main()

