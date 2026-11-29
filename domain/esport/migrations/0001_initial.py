"""LolGame(경기 정보, Video 1:1) 을 만들고 예전 Video 칸(opgg_match·set_number·header)을 옮긴다. Player 는 테이블 그대로 상태만 받는다."""
import django.db.models.deletion
from django.db import migrations, models


def copy_lol(apps, schema_editor):
    Video = apps.get_model("matches", "Video")
    LolGame = apps.get_model("esport", "LolGame")
    for v in Video.objects.filter(genre="lol"):
        LolGame.objects.create(video_id=v.id, opgg_match=v.opgg_match, set_number=v.set_number, header=v.header or {})


class Migration(migrations.Migration):
    initial = True
    dependencies = [("matches", "0017_video")]

    operations = [
        migrations.SeparateDatabaseAndState(state_operations=[
            migrations.CreateModel(
                name="Player",
                fields=[
                    ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                    ("name", models.CharField(max_length=50, unique=True)),
                    ("name_ko", models.CharField(blank=True, max_length=50)),
                    ("team", models.CharField(blank=True, max_length=20)),
                    ("updated_at", models.DateTimeField(auto_now=True)),
                ],
                options={"ordering": ["team", "name"], "db_table": "matches_player"},
            ),
        ]),
        migrations.CreateModel(
            name="LolGame",
            fields=[
                ("video", models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, primary_key=True,
                                               related_name="lol", serialize=False, to="matches.video")),
                ("opgg_match", models.PositiveIntegerField(blank=True, null=True)),
                ("set_number", models.PositiveIntegerField(blank=True, null=True)),
                ("header", models.JSONField(blank=True, default=dict)),
            ],
        ),
        migrations.RunPython(copy_lol, migrations.RunPython.noop)  # 되돌리기 복사는 matches 0018,
    ]
