import http from 'k6/http';
import { check, sleep } from 'k6';

const base = (__ENV.BASE_URL || '').replace(/\/$/, '');
if (!base) throw new Error('Set BASE_URL to the deployed API origin, e.g. https://api.example.com');

export const options = {
  stages: [
    { duration: '1m', target: 100 },
    { duration: '2m', target: 500 },
    { duration: '2m', target: 1000 },
    { duration: '1m', target: 0 },
  ],
  thresholds: {
    http_req_failed: ['rate<0.01'],
    http_req_duration: ['p(95)<1000'],
  },
};

export default function () {
  const paths = ['/api/public/events', '/api/public/fixtures', '/api/public/announcements'];
  for (const path of paths) {
    const response = http.get(`${base}${path}`, { tags: { endpoint: path } });
    check(response, { [`${path} returns 200`]: (r) => r.status === 200 });
  }
  sleep(1);
}
