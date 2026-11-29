"""GameVideo → Video (테이블 이름 그대로), Player 는 esport 앱으로 (테이블 그대로, 상태만 옮김)."""
from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("matches", "0016_gamevideo_episode_gamevideo_genre_and_more"), ("drama", "0001_initial")]  # drama FK 를 먼저 만든 뒤 이름 바꾸기

    operations = [
        migrations.AlterModelTable("gamevideo", "matches_gamevideo"),
        migrations.RenameModel("GameVideo", "Video"),
        migrations.SeparateDatabaseAndState(state_operations=[migrations.DeleteModel("Player")]),
    ]
