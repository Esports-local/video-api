"""평가 묶음에서 어느 날 돈 실행만 다른 묶음 이름으로 옮긴다 (2026-12-04, baseline 에 11-25 실행이 섞인 것 정리).

    python manage.py split_eval_batch baseline-sonnet current-sonnet --date 2026-11-25
"""

from datetime import date, datetime, time, timedelta
from datetime import timezone

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from skills.models import SkillEvalRun

STORED_TZ = timezone.utc  # 결과 파일의 at(한국 시각, 시간대 없음)이 UTC 로 저장돼 있어 날짜도 그 값으로 비교한다


class Command(BaseCommand):
    help = "평가 묶음에서 --date(한국 날짜)에 돈 실행을 다른 묶음 이름으로 옮긴다"

    def add_arguments(self, parser):
        parser.add_argument("batch")
        parser.add_argument("to")
        parser.add_argument("--date", required=True, help="YYYY-MM-DD (결과 파일 at 의 날짜)")
        parser.add_argument("--dry-run", action="store_true")

    def handle(self, batch, to, date: str, dry_run: bool, **_):
        try:
            day = datetime.combine(datetime.strptime(date, "%Y-%m-%d").date(), time(), STORED_TZ)
        except ValueError as e:
            raise CommandError("--date 는 YYYY-MM-DD") from e
        runs = SkillEvalRun.objects.filter(batch=batch, ran_at__gte=day, ran_at__lt=day + timedelta(days=1))
        clash = SkillEvalRun.objects.filter(batch=to, case_id__in=runs.values("case_id")).values_list("case_id", "run")
        moving = set(runs.values_list("case_id", "run"))
        if moving & set(clash):
            raise CommandError(f"{to} 에 같은 (요청, 회차)가 이미 있습니다: {sorted(moving & set(clash))[:5]}")
        self.stdout.write(f"{batch} → {to}: {len(moving)}개 ({date})")
        if not dry_run:
            with transaction.atomic():
                runs.update(batch=to)
