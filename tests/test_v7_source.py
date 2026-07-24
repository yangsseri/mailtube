from pathlib import Path
ROOT=Path(__file__).parents[1]
def test_v7_assets():
 assert (ROOT/'database/migrations/V7_0_001_operations_center.sql').exists()
 urls=(ROOT/'search_service/mailarchive/urls.py').read_text(encoding='utf-8')
 for name in ['parse_failures','image_profiler','evidence_center','system_settings']: assert name in urls
def test_no_opensearch_in_v7_requirements():
 assert 'opensearch' not in (ROOT/'requirements.txt').read_text(encoding='utf-8').lower()
