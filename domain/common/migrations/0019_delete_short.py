"""숏폼(Short) 기능 삭제."""
from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("matches", "0018_video_remove_genre_fields")]

    operations = [migrations.DeleteModel("Short")]
