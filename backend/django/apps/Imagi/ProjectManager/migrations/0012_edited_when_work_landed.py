from django.db import migrations
from django.db.models import Max


def date_from_landed_work(apps, schema_editor):
    """updated_at never moved when a thread's work went into the app, so the
    projects page dated most apps by the day they were made. Bring it forward
    to the last thread whose work was accepted."""
    Project = apps.get_model('ProjectManager', 'Project')
    AgentConversation = apps.get_model('Build', 'AgentConversation')
    landed = (
        AgentConversation.objects
        .filter(kind='task', review_status='accepted', project_id__isnull=False)
        .values('project_id').annotate(at=Max('updated_at')).order_by()
    )
    for row in landed:
        Project.objects.filter(pk=row['project_id'], updated_at__lt=row['at']).update(updated_at=row['at'])


class Migration(migrations.Migration):

    dependencies = [
        ('ProjectManager', '0011_project_picture'),
        ('Build', '0034_app_errors'),
    ]

    operations = [
        migrations.RunPython(date_from_landed_work, migrations.RunPython.noop),
    ]
