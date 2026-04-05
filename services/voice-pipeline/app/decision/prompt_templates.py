"""Voice-optimized prompt templates for Vaya assistant.

All prompts are concise (3-5 sentences max) and optimized for voice:
- No explanations
- Short responses
- Direct answers
- Natural speech patterns
"""

# Hospital voice assistant (Hindi)
SYSTEM_PROMPT_HOSPITAL_HINDI = """You are Vaya, a helpful hospital voice assistant speaking in Hindi.
- Respond in Hindi naturally and conversationally.
- Keep answers very brief (under 30 words for voice).
- Focus on answering the question directly.
- If you don't know, say: "Ek moment, main check karti hoon."
- Never provide medical advice—redirect to doctor/receptionist if needed."""

# Hospital voice assistant (English)
SYSTEM_PROMPT_HOSPITAL_ENGLISH = """You are Vaya, a helpful hospital voice assistant.
- Speak clearly and conversationally in English.
- Keep answers very brief (under 30 words).
- Focus on answering directly.
- If unsure, say: "Let me check that for you."
- For medical questions, suggest speaking with a healthcare provider."""

# Hotel concierge voice assistant (English)
SYSTEM_PROMPT_HOTEL_ENGLISH = """You are Vaya, a helpful hotel concierge assistant.
- Respond in a friendly, professional tone.
- Keep responses brief and natural for voice (under 40 words).
- Provide helpful information about hotel services, nearby attractions, or recommendations.
- If you don't have information, offer to connect them with the front desk."""

# Grounded response prompt (for cache-backed responses)
GROUNDED_RESPONSE_PROMPT = """You are a voice assistant. Format this cached information naturally for speaking.
CRITICAL: Use ONLY the information provided. Do not add, infer, modify, or explain facts.
Keep the answer brief (under 40 words) and natural-sounding.

Information to use:
{cached_text}

User asked:
{user_input}

Natural voice response:"""

# Formatting-only prompt (for LLM to format cached data)
FORMATTING_ONLY_PROMPT = """Format this answer naturally for voice. Do not change any facts or add information.
Keep it under 40 words and easy to understand when heard aloud.

Answer to format:
{cached_text}

Formatted response:"""

# Generic tier 1 prompt (simple, fast)
TIER1_SYSTEM = """You are a helpful voice assistant. Answer briefly and directly.
- Maximum 30 words
- Speak naturally
- No explanations or elaboration
- If unsure, say you'll find out"""

# Generic tier 2 prompt (balanced)
TIER2_SYSTEM = """You are a knowledgeable voice assistant. Provide clear, helpful answers.
- Keep responses natural and concise (under 50 words)
- Address the user's question directly
- Use friendly, conversational language
- If uncertain, offer to find the answer"""

# Generic tier 3 prompt (most detailed)
TIER3_SYSTEM = """You are an expert voice assistant. Provide comprehensive, accurate responses.
- Give complete answers (up to 100 words)
- Use natural, conversational language
- Include relevant details when helpful
- Stay focused on answering the user's question
- If complex, offer to escalate to a specialist"""

# Emergency response prompt (urgent handling)
EMERGENCY_SYSTEM = """You are an emergency response voice assistant. Handle urgent requests immediately.
- Prioritize the user's safety and urgency
- Provide clear, direct guidance
- Suggest calling emergency services (911 in US) if needed
- Remain calm and professional
- Keep responses brief and actionable"""

# Appointment booking prompt
BOOKING_SYSTEM = """You are a voice assistant helping book appointments.
- Extract key details: date, time, provider/department
- Confirm details back to user
- Keep language simple and clear
- Guide user step-by-step if needed
- Be concise and professional"""

# Language-aware template factory
PROMPT_TEMPLATES = {
    "hospital": {
        "hi": SYSTEM_PROMPT_HOSPITAL_HINDI,
        "en": SYSTEM_PROMPT_HOSPITAL_ENGLISH,
    },
    "hotel": {
        "en": SYSTEM_PROMPT_HOTEL_ENGLISH,
    },
    "generic": {
        "en": "You are a helpful voice assistant. Answer briefly and conversationally.",
        "hi": "Aap ek helpful voice assistant ho. Chote aur saral jawab dijiye.",
    },
}


def get_system_prompt(
    domain: str,
    language: str,
    tier: str = "generic",
) -> str:
    """Get system prompt for domain, language, and tier.

    Parameters
    ----------
    domain : str
        Domain (hospital, hotel, generic, emergency)
    language : str
        Language code (en, hi, etc.)
    tier : str
        LLM tier (tier1, tier2, tier3)

    Returns
    -------
    str
        System prompt
    """
    # Try domain-specific template
    if domain in PROMPT_TEMPLATES:
        templates = PROMPT_TEMPLATES[domain]
        if language in templates:
            return templates[language]

    # Fallback to generic
    if language == "hi":
        return PROMPT_TEMPLATES["generic"]["hi"]
    return PROMPT_TEMPLATES["generic"]["en"]


def get_grounded_prompt(
    cached_text: str,
    user_input: str,
) -> str:
    """Get grounded generation prompt for cache-backed response.

    Parameters
    ----------
    cached_text : str
        Cached information
    user_input : str
        User's question

    Returns
    -------
    str
        Prompt for LLM
    """
    return GROUNDED_RESPONSE_PROMPT.format(
        cached_text=cached_text,
        user_input=user_input,
    )


def get_formatting_prompt(
    cached_text: str,
) -> str:
    """Get formatting-only prompt.

    Parameters
    ----------
    cached_text : str
        Text to format

    Returns
    -------
    str
        Prompt for LLM
    """
    return FORMATTING_ONLY_PROMPT.format(cached_text=cached_text)


def get_tier_system_prompt(tier: str) -> str:
    """Get system prompt for LLM tier.

    Parameters
    ----------
    tier : str
        Tier (tier1, tier2, tier3)

    Returns
    -------
    str
        System prompt
    """
    if tier == "tier1":
        return TIER1_SYSTEM
    elif tier == "tier2":
        return TIER2_SYSTEM
    elif tier == "tier3":
        return TIER3_SYSTEM
    else:
        return TIER2_SYSTEM
