
from django.contrib.auth.decorators import login_required
from django.contrib.auth import get_user_model
from django.db.models import Q
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.contrib import messages as django_messages

from .models import Conversation, Message

User = get_user_model()


@login_required
def inbox(request):
    conversations = (
        Conversation.objects.filter(participants=request.user)
        .prefetch_related('participants', 'messages')
        .order_by('-updated_at')
    )

    return render(request, 'messaging/inbox.html', {
        'conversations': conversations,
    })


@login_required
def start_conversation(request, user_id):
    recipient = get_object_or_404(User, pk=user_id)

    if recipient == request.user:
        django_messages.error(request, "You cannot message yourself.")
        return redirect('core:dashboard')

    if request.method == 'POST':
        conversation = Conversation.objects.filter(
            participants=request.user
        ).filter(
            participants=recipient
        ).first()

        if conversation is None:
            conversation = Conversation.objects.create()
            conversation.participants.add(request.user, recipient)

        return redirect('messaging:conversation', conversation_id=conversation.id)

    return render(request, 'messaging/start_conversation.html', {
        'recipient': recipient,
    })


@login_required
def conversation_detail(request, conversation_id):
    conversation = get_object_or_404(
        Conversation,
        pk=conversation_id,
        participants=request.user
    )

    other_participant = conversation.participants.exclude(
        pk=request.user.pk
    ).first()

    if other_participant is None:
        return HttpResponseForbidden("Invalid conversation.")

    if request.method == 'POST':
        content = request.POST.get('content', '').strip()

        if content:
            Message.objects.create(
                conversation=conversation,
                sender=request.user,
                content=content
            )
            conversation.save()

        return redirect(
            'messaging:conversation',
            conversation_id=conversation.id
        )

    conversation.messages.exclude(sender=request.user).filter(
        is_read=False
    ).update(is_read=True)

    return render(request, 'messaging/conversation.html', {
        'conversation': conversation,
        'other_participant': other_participant,
        'messages_list': conversation.messages.select_related('sender'),
    })

