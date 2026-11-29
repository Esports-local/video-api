"""DramaEpisode(회차 정보, Video 1:1) 를 만들고 예전 Video 칸(episode·tmdb_query)과 results["tmdb"] 를 옮긴다."""
import django.db.models.deletion
from django.db import migrations, models


def copy_drama(apps, schema_editor):
    Video = apps.get_model("matches", "Video")
    DramaEpisode = apps.get_model("drama", "DramaEpisode")
    for v in Video.objects.filter(genre="drama"):
        results = dict(v.results or {})
        tmdb = results.pop("tmdb", None) or {}
        DramaEpisode.objects.create(video_id=v.id, episode=v.episode, tmdb_query=v.tmdb_query, tmdb=tmdb)
        if tmdb:
            v.results = results
            v.save(update_fields=["results"])


class Migration(migrations.Migration):
    dependencies = [("drama", "0001_initial"), ("matches", "0017_video")]

    operations = [
        migrations.CreateModel(
            name="DramaEpisode",
            fields=[
                ("video", models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, primary_key=True,
                                               related_name="drama", serialize=False, to="matches.video")),
                ("episode", models.PositiveIntegerField(blank=True, null=True)),
                ("tmdb_query", models.CharField(blank=True, max_length=200)),
                ("tmdb", models.JSONField(blank=True, default=dict)),
            ],
        ),
        migrations.RunPython(copy_drama, migrations.RunPython.noop)  # 되돌리기 복사는 matches 0018,
    ]
