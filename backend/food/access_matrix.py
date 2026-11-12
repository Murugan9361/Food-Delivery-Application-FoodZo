import os
import re
import sys
import django
from decimal import Decimal

if __name__ == '__main__':
    backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if backend_dir not in sys.path:
        sys.path.insert(0, backend_dir)
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
    django.setup()

from django.urls import get_resolver
from django.urls.resolvers import URLPattern, URLResolver
from django.contrib.auth.models import User
from rest_framework.test import APIClient
from food.models import Restaurant, Order, MenuItem, UserProfile


def get_all_api_endpoints():
    """
    Walks Django's URL resolver and extracts all endpoints under /api/.
    Returns list of dicts with raw_pattern, path, callback, view_class, methods.
    """
    resolver = get_resolver()
    endpoints = []

    def walk(patterns, prefix=''):
        for p in patterns:
            if isinstance(p, URLPattern):
                full_path = prefix + str(p.pattern)
                cb = p.callback
                cls = getattr(cb, 'view_class', None)
                methods = []
                if cls:
                    for m in ['get', 'post', 'put', 'patch', 'delete']:
                        if hasattr(cls, m) and m not in ['options']:
                            methods.append(m.upper())
                else:
                    methods = ['GET']

                endpoints.append({
                    'pattern': full_path,
                    'callback': cb,
                    'view_class': cls,
                    'methods': methods or ['GET']
                })
            elif isinstance(p, URLResolver):
                walk(p.url_patterns, prefix + str(p.pattern))

    walk(resolver.url_patterns)
    return [e for e in endpoints if e['pattern'].startswith('api/')]


def classify_endpoint(path):
    """
    Determines expected access rules for a given endpoint.
    Returns: category, rules dict or None if undeclared.
    """
    normalized = '/' + path if not path.startswith('/') else path

    # 1. Super Admin Endpoints
    if normalized.startswith('/api/superadmin/'):
        return 'SUPER_ADMIN', {
            'anonymous': 401,
            'customer': 403,
            'owner': 403,
            'rider': 403,
            'superadmin': 'ALLOWED'
        }

    # 2. Restaurant Owner Endpoints
    if normalized.startswith('/api/owner/'):
        return 'OWNER', {
            'anonymous': 401,
            'customer': 403,
            'owner': 'ALLOWED',
            'rider': 403,
            'superadmin': 403
        }

    # 3. Rider & Delivery Endpoints
    if normalized.startswith('/api/delivery/') or normalized.startswith('/api/rider/'):
        return 'RIDER', {
            'anonymous': 401,
            'customer': 403,
            'owner': 403,
            'rider': 'ALLOWED',
            'superadmin': 403
        }

    # 4. Customer Endpoints
    customer_prefixes = [
        '/api/cart/', '/api/orders/', '/api/addresses/',
        '/api/wallet/', '/api/favorites/', '/api/customer/',
        '/api/reviews/', '/api/coupons/validate/'
    ]
    if any(normalized.startswith(pfx) for pfx in customer_prefixes):
        return 'CUSTOMER', {
            'anonymous': 401,
            'customer': 'ALLOWED',
            'owner': 403,
            'rider': 403,
            'superadmin': 403
        }

    # 5. Public Endpoints
    public_prefixes = [
        '/api/restaurants', '/api/auth/', '/api/banners',
        '/api/cuisines', '/api/collections', '/api/login',
        '/api/register', '/api/health', '/api/track',
        '/api/token/refresh/', '/api/search/suggest/',
        '/api/coupons/', '/api/webhooks/', '/api/t/'
    ]
    if any(normalized.startswith(pfx) for pfx in public_prefixes):
        return 'PUBLIC', {
            'anonymous': 'ALLOWED',
            'customer': 'ALLOWED',
            'owner': 'ALLOWED',
            'rider': 'ALLOWED',
            'superadmin': 'ALLOWED'
        }

    # 6. Shared Authenticated Endpoints
    shared_prefixes = [
        '/api/profile/', '/api/me/', '/api/notifications/',
        '/api/support/tickets/'
    ]
    if any(normalized.startswith(pfx) for pfx in shared_prefixes):
        return 'SHARED_AUTHENTICATED', {
            'anonymous': 401,
            'customer': 'ALLOWED',
            'owner': 'ALLOWED',
            'rider': 'ALLOWED',
            'superadmin': 'ALLOWED'
        }

    return 'UNDECLARED', None


def resolve_sample_path(pattern, sample_context):
    """
    Substitutes path converters like <int:pk>, <int:restaurant_id> with real sample IDs.
    """
    path = '/' + pattern if not pattern.startswith('/') else pattern
    # Remove regex anchors if any
    path = path.lstrip('^').rstrip('$')

    # Replace parameter patterns
    replacements = {
        r'<int:pk>': str(sample_context.get('pk', 1)),
        r'<int:restaurant_id>': str(sample_context.get('restaurant_id', 1)),
        r'<int:rider_id>': str(sample_context.get('rider_id', 1)),
        r'<int:customer_id>': str(sample_context.get('customer_id', 1)),
        r'<int:order_id>': str(sample_context.get('order_id', 1)),
        r'<str:category>': 'Tiffin',
        r'<path:path>': 'test',
    }

    for pat, val in replacements.items():
        path = re.sub(pat, val, path)

    # Any remaining generic <type:name>
    path = re.sub(r'<[^>]+>', '1', path)
    return path


def run_matrix_audit(report_file='ACCESS_REPORT.md'):
    """
    Tests every endpoint x every role against expected access rules.
    Writes ACCESS_REPORT.md and returns summary metrics.
    """
    endpoints = get_all_api_endpoints()

    # Get sample IDs
    sample_context = {
        'pk': 1,
        'restaurant_id': 1,
        'rider_id': 1,
        'customer_id': 1,
        'order_id': 1
    }
    r = Restaurant.objects.first()
    if r:
        sample_context['restaurant_id'] = r.id
        sample_context['pk'] = r.id

    client = APIClient()

    # Users
    users = {
        'anonymous': None,
        'customer': User.objects.filter(profile__role='CUSTOMER').first(),
        'owner': User.objects.filter(profile__role='RESTAURANT_OWNER').first(),
        'rider': User.objects.filter(profile__role__in=['RIDER', 'DELIVERY']).first(),
        'superadmin': User.objects.filter(profile__role='SUPER_ADMIN').first(),
    }

    results = []
    total_checks = 0
    passed_checks = 0
    failed_checks = 0

    for ep in endpoints:
        pattern = ep['pattern']
        category, rules = classify_endpoint(pattern)

        for method in ep['methods']:
            if method not in ['GET', 'POST']:
                # Audit primary methods for comprehensive matrix
                continue

            test_path = resolve_sample_path(pattern, sample_context)

            if not rules:
                # Undeclared rule fails immediately
                results.append({
                    'endpoint': test_path,
                    'method': method,
                    'role': 'ALL',
                    'category': 'UNDECLARED',
                    'expected': 'Explicit access rule declared',
                    'actual': 'Missing access rule',
                    'status': 'FAIL'
                })
                total_checks += 1
                failed_checks += 1
                continue

            for role, expected_rule in rules.items():
                total_checks += 1
                user = users[role]
                if user:
                    client.force_authenticate(user=user)
                else:
                    client.force_authenticate(user=None)

                try:
                    if method == 'GET':
                        res = client.get(test_path)
                    elif method == 'POST':
                        res = client.post(test_path, {}, format='json')
                    else:
                        res = client.generic(method, test_path)
                    actual_code = res.status_code
                except Exception as ex:
                    actual_code = 500

                # Determine PASS or FAIL
                is_pass = False
                if expected_rule == 401:
                    is_pass = (actual_code == 401)
                elif expected_rule == 403:
                    is_pass = (actual_code == 403)
                elif expected_rule == 'ALLOWED':
                    # Allowed requests must NOT be 401, 403, or 500 (except login endpoints where 400/401 is standard for empty credentials)
                    if 'login' in test_path and method == 'POST':
                        is_pass = (actual_code in [200, 400, 401])
                    else:
                        is_pass = (actual_code not in [401, 403, 500])

                if is_pass:
                    passed_checks += 1
                    status_str = 'PASS'
                else:
                    failed_checks += 1
                    status_str = 'FAIL'

                results.append({
                    'endpoint': test_path,
                    'method': method,
                    'role': role,
                    'category': category,
                    'expected': str(expected_rule),
                    'actual': str(actual_code),
                    'status': status_str
                })

    # Write report
    workspace_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    report_path = os.path.join(workspace_root, report_file)
    with open(report_path, 'w', encoding='utf-8') as f:
        f.write("# API ACCESS MATRIX REPORT\n\n")
        f.write(f"- **Total Checks:** {total_checks}\n")
        f.write(f"- **Passed:** {passed_checks}\n")
        f.write(f"- **Failed:** {failed_checks}\n")
        f.write(f"- **Coverage:** {len(endpoints)} unique endpoint patterns\n\n")

        f.write("## Matrix Breakdown\n\n")
        f.write("| Endpoint | Method | Role | Category | Expected | Actual | Result |\n")
        f.write("|---|---|---|---|---|---|---|\n")
        for r in results:
            badge = "✅ PASS" if r['status'] == 'PASS' else "❌ FAIL"
            f.write(f"| `{r['endpoint']}` | `{r['method']}` | **{r['role']}** | {r['category']} | {r['expected']} | {r['actual']} | {badge} |\n")

    print(f"Matrix Audit Completed: {passed_checks}/{total_checks} passed. Failed: {failed_checks}. Report: {report_path}")
    return total_checks, passed_checks, failed_checks, results


if __name__ == '__main__':
    run_matrix_audit()
