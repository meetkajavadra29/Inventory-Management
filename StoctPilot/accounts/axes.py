from datetime import timedelta

from django.conf import settings
from django.shortcuts import render
from django.utils import timezone

from axes.models import AccessAttempt


def lockout_response(request, credentials):
    username = (
        (credentials or {}).get('username')
        or request.POST.get('username', '')
    )

    cooloff = settings.AXES_COOLOFF_TIME

    if isinstance(cooloff, (int, float)):
        cooloff = timedelta(hours=cooloff)

    latest_attempt = AccessAttempt.objects.filter(
        username=username
    ).order_by('-attempt_time').first()

    if latest_attempt:
        unlock_at = latest_attempt.attempt_time + cooloff
    else:
        unlock_at = timezone.now() + cooloff

    return render(
        request,
        'accounts/lockout.html',
        {
            'username': username,
            'failure_limit': settings.AXES_FAILURE_LIMIT,
            'unlock_at': unlock_at,
        },
        status=settings.AXES_HTTP_RESPONSE_CODE,
    )