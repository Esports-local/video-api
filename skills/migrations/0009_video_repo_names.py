"""11-30 레포 이름 변경(esports-* → video-*) 전에 저장된 레포 이름을 새 이름으로 (12-01).

옛 이름이 남아 있으면 "고칠 방법"의 적용 버튼이 옛 이름을 보내 "repo 는 video-analyzer, video-api, video-ui 중 하나입니다"로 거절됐다.
"""
from django.db import migrations

OLD = {"esports-analyzer": "video-analyzer", "esports-api": "video-api", "esports-ui": "video-ui"}


def forward(apps, schema_editor):
    for name in ("SkillEvalRun", "SkillFix", "SkillUsage", "SkillEvalCase"):
        model = apps.get_model("skills", name)
        for old, new in OLD.items():
            model.objects.filter(repo=old).update(repo=new)
    Job = apps.get_model("skills", "SkillEvalJob")
    for job in Job.objects.all():
        repo = (job.params or {}).get("repo")
        if repo in OLD:
            job.params = {**job.params, "repo": OLD[repo]}
            job.save(update_fields=["params"])
    Fix = apps.get_model("skills", "SkillFix")
    for fix in Fix.objects.all():
        others = (fix.data or {}).get("others")
        if others and any(x in OLD for x in others):
            fix.data = {**fix.data, "others": [OLD.get(x, x) for x in others]}
            fix.save(update_fields=["data"])


class Migration(migrations.Migration):
    dependencies = [("skills", "0008_try_proposed")]
    operations = [migrations.RunPython(forward, migrations.RunPython.noop)]
