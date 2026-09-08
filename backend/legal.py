"""Legal documents, served rather than compiled into the app.

Wording changes far more often than the app ships, and a privacy policy that
lags what the code does is a compliance problem rather than a typo. Keeping
these here means the client's lawyer can revise the text and it reaches every
member on their next screen load.

    GET /api/legal            index, for the app's Legal screen
    GET /api/legal/{slug}     one document as JSON
    GET /legal/{slug}         the same document as a public web page

The public HTML route exists because Apple and Google both require a privacy
policy at a URL reachable without signing in.

  ---------------------------------------------------------------------------
  THESE ARE DRAFTS, NOT LEGAL ADVICE. They are written to describe accurately
  what this codebase actually does, which is the part a lawyer cannot check
  for you. Every bracketed [PLACEHOLDER] must be filled in, and the whole set
  reviewed by an Australian lawyer, before launch. Health and fitness data
  about identifiable people is "sensitive information" under the Privacy Act
  1988 (Cth) and carries obligations beyond ordinary personal information.
  ---------------------------------------------------------------------------
"""

# The operating entity. Anything still bracketed below is outstanding.
ENTITY = "Hyper Fit Pty Ltd (ABN 71 666 386 750)"
TRADING_AS = "HYPERFIT360"
ADDRESS = "3/636 Whitehorse Road, Mitcham VIC 3132, Australia"
CONTACT_EMAIL = "admin@hyperfit.com.au"
CONTACT_PHONE = "0421 327 425"

# Bump when the substance changes; the app compares it against what a member
# last accepted, so a material change can be re-consented rather than assumed.
VERSION = "2026-09-08"

_INTRO = (
    f"{TRADING_AS} is operated by {ENTITY} of {ADDRESS} "
    f"(\"we\", \"us\"). This document applies to the {TRADING_AS} mobile app "
    "and the services provided through it."
)


PRIVACY = {
    "slug": "privacy",
    "title": "Privacy Policy",
    "summary": "What we collect, why, who we share it with, and how to get it deleted.",
    "sections": [
        {"heading": "Who we are", "body": [
            _INTRO,
            "This policy is our Australian Privacy Principles (APP 1.3) policy. "
            "It explains how we handle personal information under the Privacy Act "
            "1988 (Cth) and the Health Records Act 2001 (Vic).",
        ]},

        {"heading": "The short version", "body": [
            "We collect what we need to coach you and nothing we do not. We do not "
            "sell your information, we do not use it for advertising, and you can "
            "delete your account and its data from inside the app at any time.",
        ]},

        {"heading": "What we collect", "body": [
            "Account details: your name, email address, mobile number, date of "
            "birth, and a password (stored only as a cryptographic hash, never as "
            "the password itself). If you sign in with Apple or Google we receive "
            "your name and email address from them, not your password.",

            "Health and fitness information: your training goals, training "
            "history, injuries and physical restrictions, pre-exercise screening "
            "(PAR-Q) answers, workout logs and the weights you lift, assessment "
            "results, daily readiness such as sleep, soreness and stress, body "
            "measurements you record, nutrition targets and meals logged, and "
            "recovery sessions. Australian law treats this as sensitive "
            "information and we only collect it with your consent.",

            "Emergency contact and, for members under 18, guardian details.",

            "Photos you choose to upload: a profile picture, and any photo you "
            "post to the community feed.",

            "Messages you post in the community feed, check-ins you send your "
            "coach, and reports you make about other members' content.",

            "Connected services, if you link them: session data from MyZone "
            "(effort points, heart rate, duration, calories) and activity data "
            "from Strava.",

            "Technical information needed to run the service: your device's IP "
            "address in server logs, and records of failed sign-in attempts used "
            "to block brute-force attacks.",
        ]},

        {"heading": "What we do not collect", "body": [
            "We do not collect payment card details through the app. We do not "
            "track your location in the background. We do not use advertising "
            "identifiers, third-party analytics, or tracking pixels.",
        ]},

        {"heading": "Why we collect it", "body": [
            "To provide coaching: build and adapt your program, review your "
            "check-ins, and measure your progress against your baseline.",
            "To keep you safe: screening answers, injuries and emergency contacts "
            "exist so a coach can train you appropriately and act if something "
            "goes wrong.",
            "To run the community feed and moderate it when something is reported.",
            "To contact you about your training and about the service.",
            "To meet our legal obligations, including record-keeping for health "
            "and safety.",
        ]},

        {"heading": "Who can see your information", "body": [
            "Coaches and administrators at HYPERFIT360 can see your profile, "
            "training history, check-ins, assessment results and wellbeing data. "
            "This is what lets them coach you, and every time a staff member opens "
            "a member record it is written to an audit log.",

            "Other members see only what you choose to post in the community "
            "feed: your name, your profile picture, and the posts and photos you "
            "publish. They cannot see your training data, health information or "
            "contact details.",

            "If you are under 18, your nominated guardian may receive updates "
            "about your training where you and they have consented.",
        ]},

        {"heading": "Service providers we use", "body": [
            "We use a small number of providers to run the service. They process "
            "information on our instructions only.",
            "MongoDB Atlas — the database that stores your account and training "
            "records.",
            "Render — hosting for our servers.",
            "Cloudinary — storage and delivery of photos you upload.",
            "Our email provider — sending you account and coaching emails.",
            "Anthropic — where a coach asks for a draft meal plan or a suggested "
            "reply, the relevant details are sent to Anthropic's Claude API to "
            "generate that draft. Anthropic does not use this to train models. "
            "A coach reviews every suggestion before you see it.",
            "MyZone and Strava — only if you connect them, and only to read your "
            "own activity data. We never write anything back to those accounts.",
            "Apple and Google — if you use their sign-in.",
            "Some of these providers store or process data outside Australia, "
            "including in the United States and Singapore. By using the app you "
            "consent to that transfer. We take reasonable steps to ensure they "
            "handle your information consistently with the Australian Privacy "
            "Principles.",
        ]},

        {"heading": "Members under 18", "body": [
            "We accept members under 18 with the consent of a parent or guardian, "
            "who must be recorded on the account. A guardian may ask us for a copy "
            "of their child's information, ask us to correct it, or ask us to "
            "delete the account.",
            "Members under 18 cannot post photos to the community feed.",
        ]},

        {"heading": "How long we keep it", "body": [
            "We keep your information while you are a member and for as long "
            "afterwards as we are required to. Health and fitness records "
            "connected to services we provided are kept for seven years, or "
            "until the member turns 25 if they were a child at the time, as "
            "Victorian health records law requires.",
            "If you delete your account, we delete your personal information "
            "immediately except where we are legally required to retain it. "
            "Anything retained for that reason is kept only for that purpose.",
        ]},

        {"heading": "Deleting your account", "body": [
            "Go to Profile, then Delete Account. You will be asked to type DELETE "
            "and, if you have a password, to enter it.",
            "This removes your profile, training history, check-ins, assessments, "
            "nutrition and recovery logs, health records and photos, and revokes "
            "our access to any MyZone or Strava account you connected.",
            "Posts you made in the community feed are kept but detached from you "
            "and shown as \"Former member\". Deleting them outright would remove "
            "parts of conversations other members are still having. If you want a "
            "specific post removed as well, ask us before you delete your account.",
            "Records of moderation decisions and our staff audit log are kept "
            "with your name removed.",
        ]},

        {"heading": "Accessing and correcting your information", "body": [
            "Most of your information is visible in the app and you can edit your "
            "profile directly. To request a copy of everything we hold, or to ask "
            f"us to correct something, email {CONTACT_EMAIL}. We will respond "
            "within 30 days. There is no charge for a reasonable request.",
        ]},

        {"heading": "How we protect it", "body": [
            "Connections to our servers use TLS. Passwords are hashed with bcrypt. "
            "Sign-in is rate limited and accounts lock after repeated failed "
            "attempts. Staff accounts require multi-factor authentication. Access "
            "to member records is restricted by role and logged.",
            "No system is perfectly secure. If a data breach occurs that is likely "
            "to cause you serious harm, we will notify you and the Office of the "
            "Australian Information Commissioner as the Notifiable Data Breaches "
            "scheme requires.",
        ]},

        {"heading": "Complaints", "body": [
            f"If you think we have mishandled your information, contact us at "
            f"{CONTACT_EMAIL} or {CONTACT_PHONE} and we will investigate. If you "
            "are not satisfied with our response, you can complain to the Office "
            "of the Australian Information Commissioner at oaic.gov.au or on "
            "1300 363 992.",
        ]},

        {"heading": "Changes", "body": [
            "If we change this policy in a way that materially affects you, we "
            "will tell you in the app before the change takes effect.",
        ]},
    ],
}


TERMS = {
    "slug": "terms",
    "title": "Terms of Use",
    "summary": "The agreement between you and HYPERFIT360 for using this app.",
    "sections": [
        {"heading": "Agreement", "body": [
            _INTRO,
            "By creating an account you agree to these terms. If you do not agree, "
            "do not use the app.",
        ]},

        {"heading": "Your account", "body": [
            "You must be at least 16 to hold an account in your own name. Members "
            "aged 13 to 17 may hold an account with a parent or guardian's "
            "consent, recorded on the account. We do not knowingly provide "
            "accounts to children under 13.",
            "Keep your login details to yourself. You are responsible for activity "
            "on your account. Tell us immediately if you think someone else has "
            "access to it.",
            "Give us accurate information, particularly health information. We "
            "rely on it to train you safely.",
        ]},

        {"heading": "What the app is for", "body": [
            "The app supports coaching you receive at HYPERFIT360. It is not a "
            "medical device and does not provide medical advice, diagnosis or "
            "treatment. See the Health & Safety Disclaimer.",
        ]},

        # If in-app purchases or subscriptions are ever added, this section has to
        # set out pricing, renewal and cancellation, and both stores require their
        # own billing to be used for digital goods. Today nothing is charged here.
        {"heading": "Membership and payment", "body": [
            "Gym membership, personal training and program fees are handled "
            "separately from this app, under your membership agreement with us. "
            "Nothing is charged through the app and the app does not take payment "
            "details.",
            "Questions about fees, billing or cancelling your membership go to "
            f"{CONTACT_EMAIL} or {CONTACT_PHONE}.",
        ]},

        {"heading": "Acceptable use", "body": [
            "Do not use the app to harass, threaten, bully or abuse anyone.",
            "Do not post content that is unlawful, hateful, sexually explicit, "
            "violent, or that infringes someone else's rights.",
            "Do not post photos of other people without their permission.",
            "Do not impersonate anyone, or try to access accounts, data or parts "
            "of the service you are not entitled to.",
            "Do not use the app to advertise or sell anything.",
            "The Community Guidelines set this out in full and form part of these "
            "terms.",
        ]},

        {"heading": "Content you post", "body": [
            "You keep ownership of the photos and text you post. You give us "
            "permission to store and display them within the app so the service "
            "works. You confirm you have the right to post what you post.",
            "We may remove content that breaks these terms and may suspend or "
            "close accounts that repeatedly do so.",
        ]},

        {"heading": "Availability", "body": [
            "We try to keep the app running but we do not guarantee it will always "
            "be available or error-free. We may change or withdraw features.",
        ]},

        {"heading": "Your rights under Australian Consumer Law", "body": [
            "Our services come with guarantees that cannot be excluded under the "
            "Australian Consumer Law. Nothing in these terms limits those rights.",
            "To the extent the law allows, and apart from those guarantees, we are "
            "not liable for indirect or consequential loss arising from your use "
            "of the app.",
        ]},

        {"heading": "Ending your access", "body": [
            "You can delete your account in the app at any time. We may suspend or "
            "close an account that breaches these terms, and will tell you why "
            "unless we are prevented from doing so.",
        ]},

        {"heading": "Governing law", "body": [
            "These terms are governed by the law of Victoria, Australia, and the "
            "courts of Victoria have jurisdiction.",
        ]},

        {"heading": "Contact", "body": [
            f"{ENTITY}, {ADDRESS}. {CONTACT_EMAIL} · {CONTACT_PHONE}.",
        ]},
    ],
}


HEALTH = {
    "slug": "health",
    "title": "Health & Safety Disclaimer",
    "summary": "Read before you train. This app does not replace medical advice.",
    "sections": [
        {"heading": "This is not medical advice", "body": [
            "HYPERFIT360 provides fitness coaching. The programs, nutrition "
            "guidance, readiness scores and recovery suggestions in this app are "
            "general fitness information. They are not medical advice, not a "
            "diagnosis, and not a treatment plan.",
            "This app is not a medical device. Nothing in it should be used to "
            "diagnose, treat, cure or prevent any disease or condition.",
        ]},

        {"heading": "Talk to a doctor first", "body": [
            "Get medical clearance before starting or changing a training program "
            "if you are pregnant, have a heart condition, high blood pressure, "
            "diabetes, asthma, a joint or bone problem, are recovering from injury "
            "or surgery, take prescription medication, or have not exercised "
            "regularly for some time.",
            "Our pre-exercise screening questions are a starting point, not a "
            "medical assessment.",
        ]},

        {"heading": "Stop if something is wrong", "body": [
            "Stop exercising immediately and seek medical help if you experience "
            "chest pain or pressure, severe shortness of breath, dizziness or "
            "fainting, an irregular heartbeat, or sudden severe pain.",
            "In an emergency in Australia, call 000.",
        ]},

        {"heading": "Heart rate and belt data", "body": [
            "Heart rate, effort and calorie figures from MyZone or Strava are "
            "estimates produced by those devices. They are not clinical "
            "measurements and should not be used to make health decisions.",
        ]},

        {"heading": "Nutrition", "body": [
            "Nutrition targets and meal suggestions are general guidance based on "
            "what you tell us. They are not prescribed by a dietitian and do not "
            "account for medical conditions, allergies or medication. Speak to an "
            "Accredited Practising Dietitian or your doctor before making "
            "significant dietary changes.",
            "Any AI-drafted meal plan is reviewed by a coach before you see it, "
            "but it is still general guidance, not a clinical plan.",
        ]},

        {"heading": "You accept the risk", "body": [
            "Physical training carries a risk of injury. By using this app and "
            "training with us you accept that risk and confirm you are "
            "participating voluntarily. Train within your limits and follow your "
            "coach's instructions.",
        ]},

        {"heading": "Members under 18", "body": [
            "Training for members under 18 is programmed with their age in mind "
            "and requires guardian consent. A guardian should read this disclaimer "
            "with them.",
        ]},
    ],
}


COMMUNITY = {
    "slug": "community",
    "title": "Community Guidelines",
    "summary": "How we expect members to behave in the community feed, and what happens if they do not.",
    "sections": [
        {"heading": "The point of the feed", "body": [
            "The community feed is for members to share progress, encourage each "
            "other and hear about what is on at the gym. Treat it like the gym "
            "floor: everyone is somewhere different in their training and everyone "
            "deserves to feel welcome.",
        ]},

        {"heading": "Not allowed", "body": [
            "Harassment, bullying, or targeting anyone — including about their "
            "body, ability, or appearance.",
            "Hateful content about race, ethnicity, religion, disability, sex, "
            "gender identity or sexual orientation.",
            "Nudity or sexual content.",
            "Violence, threats, or content that encourages self-harm or "
            "disordered eating.",
            "Photos of other people posted without their permission, and photos "
            "taken in change rooms or bathrooms — ever.",
            "Spam, scams, and advertising.",
            "Medical claims, supplement pushing, or telling other members what to "
            "do about an injury.",
        ]},

        {"heading": "Reporting something", "body": [
            "Press and hold any post and choose Report. Tell us which category "
            "fits. The post disappears from your feed straight away.",
            "A coach reviews reports within 24 hours and either removes the post "
            "or leaves it up. A post reported by several members independently is "
            "hidden automatically while it waits for review.",
        ]},

        {"heading": "Blocking someone", "body": [
            "Press and hold any post and choose Block. You will not see anything "
            "that member posts. You can undo it in Profile under Blocked Members. "
            "Blocking is yours alone — we do not tell the other member.",
        ]},

        {"heading": "What we do about breaches", "body": [
            "Depending on how serious it is: we remove the post, we warn the "
            "member, we suspend their access to the feed, or we close their "
            "account. Anything unlawful is reported to police.",
        ]},

        {"heading": "Getting in touch", "body": [
            f"If something needs attention faster than a report, contact us at "
            f"{CONTACT_EMAIL} or {CONTACT_PHONE}.",
        ]},
    ],
}


DOCUMENTS = {d["slug"]: d for d in (PRIVACY, TERMS, HEALTH, COMMUNITY)}

# Order matters: this is how they are listed on the app's Legal screen.
ORDER = ["privacy", "terms", "health", "community"]


def index() -> list[dict]:
    return [{"slug": s, "title": DOCUMENTS[s]["title"],
             "summary": DOCUMENTS[s]["summary"]} for s in ORDER]


def get(slug: str) -> dict | None:
    doc = DOCUMENTS.get(slug)
    return {**doc, "version": VERSION} if doc else None


def as_html(slug: str) -> str | None:
    """A plain, self-contained page - no scripts, no fonts, no tracking.

    App review opens this in a browser with no session, so it cannot depend on
    anything from the app.
    """
    from html import escape

    doc = DOCUMENTS.get(slug)
    if not doc:
        return None

    parts = []
    for section in doc["sections"]:
        paras = "".join(f"<p>{escape(p)}</p>" for p in section["body"])
        parts.append(f"<h2>{escape(section['heading'])}</h2>{paras}")

    others = "".join(
        f'<a href="/legal/{s}">{escape(DOCUMENTS[s]["title"])}</a>'
        for s in ORDER if s != slug)

    return f"""<!doctype html>
<html lang="en-AU"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(doc['title'])} · {TRADING_AS}</title>
<style>
  :root {{ color-scheme: light dark; }}
  body {{ margin:0 auto; padding:2rem 1.25rem 4rem; max-width:44rem; line-height:1.65;
         font:16px/1.65 system-ui,-apple-system,Segoe UI,Roboto,sans-serif; }}
  header {{ border-bottom:1px solid #8884; padding-bottom:1rem; margin-bottom:2rem; }}
  h1 {{ font-size:1.6rem; margin:0 0 .35rem; }}
  h2 {{ font-size:1.05rem; margin:2rem 0 .5rem; }}
  p {{ margin:0 0 .75rem; }}
  .meta, footer {{ opacity:.65; font-size:.875rem; }}
  footer {{ margin-top:3rem; border-top:1px solid #8884; padding-top:1rem; }}
  footer a {{ margin-right:1rem; }}
</style>
</head><body>
<header>
  <h1>{escape(doc['title'])}</h1>
  <p class="meta">{escape(TRADING_AS)} · Last updated {VERSION}</p>
</header>
{''.join(parts)}
<footer><p>{others}</p><p>{escape(ENTITY)} · {escape(ADDRESS)}<br>{escape(CONTACT_EMAIL)}</p></footer>
</body></html>"""
