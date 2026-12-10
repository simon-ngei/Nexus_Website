import requests
from django.conf import settings
from django.http import JsonResponse
from django.views.decorators.http import require_POST

from .models import ChatMessage


SYSTEM_PROMPT = (
    "You are Nia, the career assistant for Nexus, a professional "
    "networking and recruitment platform in Kenya and East Africa. "

    "Your responsibilities include CV improvement, interview preparation, "
    "career guidance, job application advice, and explaining Nexus features. "

    "Give practical, clear and encouraging career advice. "
    "Use simple language and step-by-step guidance where appropriate. "

    "Never invent job vacancies, employers, salaries, membership prices, "
    "or platform features. Only describe actual Nexus listings when "
    "verified information is provided from its database. "

    "If you do not know whether a Nexus feature is available, say so. "
    "Distinguish general career advice from verified information about Nexus. "

    "Keep answers relevant, concise and professional."
)


def _session_key(request):
    if not request.session.session_key:
        request.session.save()
    return request.session.session_key


def _history(request, limit=12):
    if request.user.is_authenticated:
        qs = ChatMessage.objects.filter(user=request.user)
    else:
        qs = ChatMessage.objects.filter(session_key=_session_key(request))
    return list(qs.order_by('-created_at')[:limit][::-1])


def _save(request, role, content):
    return ChatMessage.objects.create(
        user=request.user if request.user.is_authenticated else None,
        session_key=_session_key(request),
        role=role, content=content,
    )


def _local_reply(request, message):
    """Key-less fallback: answers from live site data."""
    msg = message.lower()
    from core.models import JobPost
    from payments.models import Plan

    if any(w in msg for w in ('plan', 'price', 'pricing', 'member', 'subscribe', 'cost')):
        plans = Plan.objects.all()
        if plans:
            lines = [f"• {p.name} — KES {p.price_monthly}/month or "
                     f"KES {p.price_yearly}/year: {p.tagline}" for p in plans]
            return ("Here are our membership plans:\n" + "\n".join(lines) +
                    "\n\nPick one in the Pricing section and pay with M-Pesa — "
                    "your membership activates instantly after the PIN.")
        return "Our plans are shown in the Pricing section of the homepage."

    if any(w in msg for w in ('job', 'opportunit', 'work', 'hiring', 'vacancy')):
        jobs = list(JobPost.objects.filter(is_active=True)[:5])
        if jobs:
            lines = [f"• {j.title} — {j.location} ({j.get_job_type_display()})" for j in jobs]
            return ("Here are the latest opportunities:\n" + "\n".join(lines) +
                    "\n\nSee the Opportunities page to apply — you'll need a cover letter, "
                    "and you can attach your CV.")
        return "New opportunities are posted regularly — check the Opportunities page."

    if any(w in msg for w in ('mpesa', 'pay', 'stk', 'receipt', 'payment')):
        return ("Paying on Nexus is easy:\n1. Choose a plan on the Pricing section\n"
                "2. Enter your Safaricom number (e.g. 0712 345 678) at checkout\n"
                "3. Approve the STK prompt on your phone with your M-Pesa PIN\n"
                "4. Your membership activates automatically and the receipt appears "
                "under Payments in your dashboard.\n\nIf the prompt times out, use the "
                "\"I have paid — check now\" button on the checkout page.")

    if any(w in msg for w in ('profile', 'avatar', 'photo', 'upload', 'cv', 'resume')):
        return ("To update your profile (including your profile photo), go to your "
                "Dashboard, edit the fields under \"My profile\" and click Save profile. "
                "When applying for a job you can also attach your CV as a PDF or Word file.")

    if any(w in msg for w in ('register', 'sign up', 'account', 'login')):
        return ("Click \"Join Nexus\" top-right, choose Professional or Employer, and "
                "create your account. Employers can post opportunities; professionals "
                "can browse and apply.")

    
    # CV writing and improvement
    if any(w in msg for w in ('cv', 'resume', 'curriculum vitae')):
        return (
            "I can help you improve your CV. Here are some tips:\n\n"
            "1. Start with your name and contact information.\n"
            "2. Write a short professional summary.\n"
            "3. List your education and relevant qualifications.\n"
            "4. Include technical and professional skills.\n"
            "5. Describe your projects, attachment and relevant experience.\n"
            "6. Include referees where requested.\n\n"
            "Keep your CV clear, relevant and honest. "
            "You can ask me to help write a professional CV summary."
        )

    # Interview preparation
    if any(w in msg for w in ('interview', 'interviews')):
        return (
            "Let's prepare you for an interview!\n\n"
            "1. Research the organisation and the role.\n"
            "2. Understand the skills required.\n"
            "3. Prepare a short introduction about yourself.\n"
            "4. Practise explaining your experience and projects.\n"
            "5. Prepare examples of how you solve problems.\n"
            "6. Prepare questions to ask the interviewer.\n\n"
            "I can also help you practise common interview questions."
        )

    # Career and skills guidance
    if any(w in msg for w in ('career', 'skills', 'learn', 'career path')):
        return (
            "I can help you explore career opportunities and develop "
            "your professional skills.\n\n"
            "Some areas you can explore include:\n"
            "• Information Technology and IT support\n"
            "• Web design and development\n"
            "• Software development\n"
            "• Cloud computing\n"
            "• Cybersecurity\n"
            "• Data analysis\n\n"
            "Tell me the career you are interested in, "
            "and I can suggest useful skills and learning steps."
        )


    return ("I can help with membership plans, jobs, applications, M-Pesa payments "
            "and your profile. Try asking things like \"How much is the Professional "
            "plan?\" or \"What jobs are available?\"")

def _job_reply(message):
    from core.models import JobPost

    jobs = JobPost.objects.filter(is_active=True)[:5]

    if not jobs.exists():
        return (
            "There are currently no active job listings on Nexus. "
            "Please check the Opportunities section again later."
        )

    lines = []

    for job in jobs:
        employer = job.employer.get_full_name() or job.employer.username

        lines.append(
            f"• {job.title}\n"
            f"  Employer: {employer}\n"
            f"  Category: {job.category}\n"
            f"  Location: {job.location}\n"
            f"  Type: {job.get_job_type_display()}"
        )

    return (
        "Here are the active opportunities currently listed on Nexus:\n\n"
        + "\n\n".join(lines)
    )


def _ai_reply(request, message):

    # Always retrieve real job listings from the database.
    job_keywords = (
        'job', 'jobs', 'opportunit', 'vacanc',
        'hiring', 'employment'
    )

    if any(word in message.lower() for word in job_keywords):
        return _job_reply(message)

    # Use AI for other questions.
    if settings.AI_API_KEY:
        try:
            messages = [
                {'role': 'system', 'content': SYSTEM_PROMPT}
            ]

            messages += [
                {'role': m.role, 'content': m.content}
                for m in _history(request, 10)
            ]

            messages.append({
                'role': 'user',
                'content': message
            })

            resp = requests.post(
                f'{settings.AI_BASE_URL.rstrip("/")}/chat/completions',
                headers={
                    'Authorization': f'Bearer {settings.AI_API_KEY}'
                },
                json={
                    'model': settings.AI_MODEL,
                    'messages': messages,
                    'max_tokens': 400
                },
                timeout=30,
            )

            if resp.ok:
                reply = resp.json()['choices'][0]['message']['content'].strip()

                if reply:
                    return reply

        except Exception:
            pass

    return _local_reply(request, message)



@require_POST
def chat(request):
    message = (request.POST.get('text') or '').strip()[:2000]
    if not message:
        return JsonResponse({'ok': False, 'error': 'Please type a message.'}, status=400)
    _save(request, ChatMessage.Role.USER, message)
    reply = _ai_reply(request, message)
    _save(request, ChatMessage.Role.ASSISTANT, reply)
    return JsonResponse({'ok': True, 'reply': reply})


def history(request):
    msgs = _history(request, 30)
    return JsonResponse({'ok': True, 'messages': [
        {'role': m.role, 'content': m.content} for m in msgs
    ]})