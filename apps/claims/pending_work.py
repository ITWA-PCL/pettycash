"""Current task owners for reminders; routing follows the existing approval stages."""
from .models import ClaimRequest


def responsible_user(claim):
    if claim.status in (ClaimRequest.Status.DRAFT, ClaimRequest.Status.RETURNED,
                        ClaimRequest.Status.PAID, ClaimRequest.Status.PENDING_CLEARANCE):
        return claim.requester
    return claim.current_approver()


def pending_recipients(claim):
    if claim.status in (ClaimRequest.Status.REJECTED, ClaimRequest.Status.CANCELLED):
        return []
    recipients = {}

    def add(user, label):
        if user and user.is_active:
            entry = recipients.setdefault(user.pk, [user, []])
            if label not in entry[1]:
                entry[1].append(label)

    if claim.status == ClaimRequest.Status.PENDING_BUDGET_APPROVAL:
        for approval in claim.budget_approvals.all():
            if approval.approved_at is None:
                add(approval.approver, f'รออนุมัติ Budget แผนก {approval.department}')
    elif claim.status != ClaimRequest.Status.COMPLETED:
        add(responsible_user(claim), claim.workflow_status_display)
    if claim.cfo_id:
        if claim.can_cfo_acknowledge(claim.cfo, 'initial'):
            add(claim.cfo, 'รอ CFO รับทราบคำขอ')
        if claim.can_cfo_acknowledge(claim.cfo, 'excess'):
            add(claim.cfo, 'รอ CFO รับทราบยอดใช้เกิน')
    return [(user, ' · '.join(labels)) for user, labels in recipients.values()]
