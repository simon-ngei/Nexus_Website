
from django.contrib.auth.decorators import login_required
from django.contrib.auth import get_user_model
from django.db.models import Q
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.contrib import messages as django_messages

from .models import Conversation, Message, HiddenMessage

User = get_user_model()

@login_required
def find_members(request):
    q = request.GET.get('q', '').strip()

    members = User.objects.exclude(
        pk=request.user.pk
    ).select_related('profile')

    if q:
        members = members.filter(
            Q(username__icontains=q) |
            Q(first_name__icontains=q) |
            Q(last_name__icontains=q) |
            Q(profile__company__icontains=q) |
            Q(profile__title__icontains=q)
        )

    return render(request, 'messaging/find_members.html', {
        'members': members,
        'q': q,
    })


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

    hidden_message_ids = HiddenMessage.objects.filter(
        user=request.user,
        message__conversation=conversation
    ).values_list('message_id', flat=True)

    messages_list = conversation.messages.exclude(
        id__in=hidden_message_ids
    ).select_related('sender')

    messages_list.exclude(
        sender=request.user
    ).filter(
        is_read=False
    ).update(is_read=True)

    return render(request, 'messaging/conversation.html', {
        'conversation': conversation,
        'other_participant': other_participant,
        'messages_list': messages_list,
    })

@login_required
def clear_chat(request, conversation_id):
    if request.method != 'POST':
        return redirect('messaging:inbox')

    conversation = get_object_or_404(
        Conversation,
        pk=conversation_id,
        participants=request.user
    )

    hidden_messages = [
        HiddenMessage(
            user=request.user,
            message=message
        )
        for message in conversation.messages.all()
    ]

    HiddenMessage.objects.bulk_create(
        hidden_messages,
        ignore_conflicts=True
    )

    django_messages.success(
        request,
        "Chat history cleared for you."
    )

    return redirect('messaging:inbox')
@login_required
def delete_message(request, message_id):
    if request.method != 'POST':
        return redirect('messaging:inbox')

    message = get_object_or_404(
        Message,
        pk=message_id,
        sender=request.user
    )

    conversation_id = message.conversation.id

    message.delete()

    django_messages.success(
        request,
        "Message deleted for everyone."
    )

    return redirect(
        'messaging:conversation',
        conversation_id=conversation_id
    )