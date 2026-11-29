"""장르별 칸을 Video 에서 뺀다 (esport.LolGame · drama.DramaEpisode 로 옮긴 뒤).
되돌리면 칸을 다시 만들고 LolGame · DramaEpisode 값을 복사해 넣는다."""
from django.db import migrations


def copy_back(apps, schema_editor):
    Video = apps.get_model("matches", "Video")
    for g in apps.get_model("esport", "LolGame").objects.all():
        Video.objects.filter(pk=g.video_id).update(opgg_match=g.opgg_match, set_number=g.set_number, header=g.header)
    for e in apps.get_model("drama", "DramaEpisode").objects.all():
        v = Video.objects.get(pk=e.video_id)
        v.episode, v.tmdb_query = e.episode, e.tmdb_query
        if e.tmdb:
            v.results = {**(v.results or {}), "tmdb": e.tmdb}
        v.save(update_fields=["episode", "tmdb_query", "results"])


class Migration(migrations.Migration):
    dependencies = [("matches", "0017_video"), ("esport", "0001_initial"), ("drama", "0002_dramaepisode")]

    operations = [
        migrations.RunPython(migrations.RunPython.noop, copy_back),  # 되돌릴 때는 칸이 다시 생긴 뒤 실행된다
        *[migrations.RemoveField("video", f) for f in ("opgg_match", "set_number", "header", "episode", "tmdb_query")],
    ]
