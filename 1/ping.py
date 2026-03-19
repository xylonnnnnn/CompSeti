import subprocess
import re
import csv


def ping_domain(domain, count=4):
    result = subprocess.run(['ping', '-c', str(count), domain], capture_output=True, text=True, timeout=20)
    output = result.stdout
    rtt_match = re.search(r'round-trip min/avg/max/stddev = ([\d.]+)/([\d.]+)/([\d.]+)/[\d.]+', output)
    if rtt_match:
        min_rtt = rtt_match.group(1)
        avg_rtt = rtt_match.group(2)
        max_rtt = rtt_match.group(3)
    else:
        min_rtt = avg_rtt = max_rtt = 'None'

    loss_match = re.search(r'([\d.]+)% packet loss', output)
    if loss_match:
        packet_loss = loss_match.group(1)
        if packet_loss == '100.0':
            success = 'Не успешно'
        else:
            success = 'Успешно'
    else:
        packet_loss = '100'
        success = 'Не успешно'

    ttl_match = re.search(r'ttl=(\d+)', output)
    if ttl_match:
        ttl = ttl_match.group(1)
    else:
        ttl = 'None'

    return {'domain': domain, 'min_rtt': min_rtt, 'avg_rtt': avg_rtt, 'max_rtt': max_rtt, 'loss %': packet_loss, 'ttl': ttl, 'status': success}

def main():
    domains = ['google.com', 'yandex.ru', 'gosuslugi.ru', 'sberbank.ru', 'wikipedia.org', 'tbank.ru', 'youtube.com', 'netflix.com', 'instagram.com', 'python.org']
    results = []
    for domain in domains:
        result = ping_domain(domain)
        results.append(result)

    with open('output.csv', 'w', newline='', encoding='utf-8') as csvfile:
        columns = ['domain', 'min_rtt', 'avg_rtt', 'max_rtt', 'loss %', 'ttl', 'status']
        writer = csv.DictWriter(csvfile, fieldnames=columns)
        writer.writeheader()
        writer.writerows(results)

if __name__ == "__main__":
    main()