"""
================= Advanced Web Crawler =================
University Module: Programming and Algorithm 2
Author: [Your Name]
Date: February 23, 2026

This file contains a complete, well-structured web crawler application demonstrating:
- Strong OOP principles
- Custom data structures
- BFS, DFS, and Priority-based crawling
- Multithreading and performance comparison
- File and SQLite persistence
- Secure coding
- Tkinter GUI
- Unit testing (unittest)

================= Imports and Logging =================
"""

# Standard Library Imports
import threading
import time
import json
import sqlite3
import hashlib
import urllib.parse
import urllib.robotparser
import re
import sys
import os
import logging
import csv
import ssl
import socket
import random
import string
import tracemalloc
import unittest
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed

# Tkinter for GUI
import tkinter as tk
from tkinter import ttk, messagebox, filedialog, scrolledtext

# Third-party for crawling
try:
    import requests
    from bs4 import BeautifulSoup
    # Suppress InsecureRequestWarning for verify=False usage
    import urllib3
    urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
except ImportError:
    requests = None
    BeautifulSoup = None

# Logging Setup
logging.basicConfig(
    filename='crawler.log',
    level=logging.INFO,
    format='%(asctime)s %(levelname)s %(threadName)s %(message)s'
)
logger = logging.getLogger(__name__)


"""
================= Utility Functions =================
"""


def is_valid_url(url):
    """Validate URL format and scheme (HTTPS/HTTP only)."""
    regex = re.compile(
        r'^(https?://)'  # http:// or https://
        r'([\w.-]+)'    # domain
        r'(:\d+)?'      # optional port
        r'(/.*)?$'       # path
    )
    return re.match(regex, url) is not None


def sanitize_input(s):
    """Sanitize input to prevent injection attacks."""
    return re.sub(r'[^\w\-:/?.=&%#]', '', s)


def get_domain(url):
    """Extract domain from URL."""
    try:
        parsed = urllib.parse.urlparse(url)
        return parsed.netloc.lower()
    except Exception:
        return ''


def normalize_url(url, base):
    """Resolve relative URLs and remove fragments."""
    url = urllib.parse.urljoin(base, url)
    url = urllib.parse.urldefrag(url)[0]
    return url


def get_robots_parser(url):
    """Get robots.txt parser for a domain."""
    domain = get_domain(url)
    scheme = urllib.parse.urlparse(url).scheme
    robots_url = f"{scheme}://{domain}/robots.txt"
    rp = urllib.robotparser.RobotFileParser()
    try:
        # Fetch robots.txt manually to handle SSL issues
        resp = requests.get(robots_url, timeout=10, verify=False)
        if resp.status_code == 200:
            rp.parse(resp.text.splitlines())
        else:
            rp.allow_all = True
    except Exception as e:
        logger.warning(f"Failed to read robots.txt: {e}")
        rp.allow_all = True
    return rp


def hash_content(content):
    """Hash page content for duplicate detection."""
    return hashlib.sha256(content.encode(errors='ignore')).hexdigest()


def validate_https(url):
    """Check HTTPS certificate validity."""
    try:
        parsed = urllib.parse.urlparse(url)
        if parsed.scheme != 'https':
            return False
        context = ssl.create_default_context()
        with socket.create_connection((parsed.hostname, 443), timeout=10) as sock:
            with context.wrap_socket(sock, server_hostname=parsed.hostname) as ssock:
                cert = ssock.getpeercert()
                return bool(cert)
    except Exception as e:
        logger.warning(f"HTTPS validation failed for {url}: {e}")
        return False


def memory_usage_mb():
    """Return current memory usage in MB."""
    tracemalloc.start()
    current, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return current / 1024 / 1024


def export_to_csv(data, filename):
    """Export list of dicts to CSV."""
    if not data:
        return
    with open(filename, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=data[0].keys())
        writer.writeheader()
        writer.writerows(data)


def export_to_json(data, filename):
    """Export data to JSON file."""
    with open(filename, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2)


def random_string(length=8):
    return ''.join(random.choices(string.ascii_letters + string.digits, k=length))


"""
================= Custom Data Structures =================
"""


class Queue:
    """
    Custom O(1) FIFO Queue using circular buffer.
    Thread-safe for multithreading.
    """
    def __init__(self, capacity=10000):
        self.capacity = capacity
        self.buffer = [None] * capacity
        self.head = 0
        self.tail = 0
        self.size = 0
        self.lock = threading.Lock()

    def enqueue(self, item):
        with self.lock:
            if self.size == self.capacity:
                raise OverflowError("Queue full")
            self.buffer[self.tail] = item
            self.tail = (self.tail + 1) % self.capacity
            self.size += 1

    def dequeue(self):
        with self.lock:
            if self.size == 0:
                return None
            item = self.buffer[self.head]
            self.buffer[self.head] = None
            self.head = (self.head + 1) % self.capacity
            self.size -= 1
            return item

    def is_empty(self):
        with self.lock:
            return self.size == 0

    def __len__(self):
        with self.lock:
            return self.size

    def to_list(self):
        with self.lock:
            return [self.buffer[(self.head + i) % self.capacity] for i in range(self.size)]

    def from_list(self, items):
        with self.lock:
            self.buffer = [None] * self.capacity
            self.head = 0
            self.tail = 0
            self.size = 0
            for item in items:
                if self.size == self.capacity:
                    raise OverflowError("Queue full")
                self.buffer[self.tail] = item
                self.tail = (self.tail + 1) % self.capacity
                self.size += 1


class Stack:
    """
    Custom LIFO Stack (thread-safe).
    """
    def __init__(self):
        self.items = []
        self.lock = threading.Lock()

    def push(self, item):
        with self.lock:
            self.items.append(item)

    def pop(self):
        with self.lock:
            if self.items:
                return self.items.pop()
            return None

    def is_empty(self):
        with self.lock:
            return len(self.items) == 0

    def __len__(self):
        with self.lock:
            return len(self.items)

    def to_list(self):
        with self.lock:
            return list(reversed(self.items))

    def from_list(self, items):
        with self.lock:
            self.items = list(items)


class PriorityQueue:
    """
    Custom min-heap Priority Queue (thread-safe).
    """
    def __init__(self):
        self.heap = []  # list of (priority, item)
        self.lock = threading.Lock()

    def push(self, item, priority):
        with self.lock:
            self.heap.append((priority, item))
            self._sift_up(len(self.heap) - 1)

    def pop(self):
        with self.lock:
            if not self.heap:
                return None
            self._swap(0, len(self.heap) - 1)
            item = self.heap.pop()
            if self.heap:
                self._sift_down(0)
            return item[1]

    def is_empty(self):
        with self.lock:
            return len(self.heap) == 0

    def _sift_up(self, idx):
        while idx > 0:
            parent = (idx - 1) // 2
            if self.heap[idx][0] < self.heap[parent][0]:
                self._swap(idx, parent)
                idx = parent
            else:
                break

    def _sift_down(self, idx):
        n = len(self.heap)
        while True:
            left = 2 * idx + 1
            right = 2 * idx + 2
            smallest = idx
            if left < n and self.heap[left][0] < self.heap[smallest][0]:
                smallest = left
            if right < n and self.heap[right][0] < self.heap[smallest][0]:
                smallest = right
            if smallest != idx:
                self._swap(idx, smallest)
                idx = smallest
            else:
                break

    def _swap(self, i, j):
        self.heap[i], self.heap[j] = self.heap[j], self.heap[i]

    def __len__(self):
        with self.lock:
            return len(self.heap)

    def to_list(self):
        with self.lock:
            return list(self.heap)

    def from_list(self, items):
        with self.lock:
            self.heap = list(items)


class Graph:
    """
    Custom Graph (adjacency list, thread-safe).
    Supports in-degree, export, and ranking.
    """
    def __init__(self):
        self.adj = {}
        self.lock = threading.Lock()

    def _add_node_unlocked(self, url):
        """Add node without acquiring lock (caller must hold lock)."""
        if url not in self.adj:
            self.adj[url] = set()

    def add_node(self, url):
        with self.lock:
            self._add_node_unlocked(url)

    def add_edge(self, src, dest):
        with self.lock:
            self._add_node_unlocked(src)
            self._add_node_unlocked(dest)
            self.adj[src].add(dest)

    def get_neighbors(self, url):
        with self.lock:
            return list(self.adj.get(url, []))

    def __contains__(self, url):
        with self.lock:
            return url in self.adj

    def nodes(self):
        with self.lock:
            return list(self.adj.keys())

    def edges(self):
        with self.lock:
            return [(src, dst) for src, dsts in self.adj.items() for dst in dsts]

    def in_degree(self):
        with self.lock:
            indeg = {node: 0 for node in self.adj}
            for src in self.adj:
                for dst in self.adj[src]:
                    indeg[dst] = indeg.get(dst, 0) + 1
            return indeg

    def top_n_linked(self, n=5):
        indeg = self.in_degree()
        return sorted(indeg.items(), key=lambda x: x[1], reverse=True)[:n]

    def to_dict(self):
        with self.lock:
            return {k: list(v) for k, v in self.adj.items()}

    def from_dict(self, d):
        with self.lock:
            self.adj = {k: set(v) for k, v in d.items()}


class VisitedURLManager:
    """
    Custom hash-based visited URL tracker (thread-safe).
    """
    def __init__(self):
        self.visited = set()
        self.lock = threading.Lock()

    def add(self, url):
        h = hashlib.sha256(url.encode()).hexdigest()
        with self.lock:
            self.visited.add(h)

    def __contains__(self, url):
        h = hashlib.sha256(url.encode()).hexdigest()
        with self.lock:
            return h in self.visited

    def __len__(self):
        with self.lock:
            return len(self.visited)

    def to_list(self):
        with self.lock:
            return list(self.visited)

    def from_list(self, items):
        with self.lock:
            self.visited = set(items)


# ================= Storage Manager =================
class StorageManager:
    """
    Handles SQLite connection, JSON persistence, and export.
    """
    def __init__(self, db_file='crawler_data.db', state_file='crawler_state.json'):
        self.db_file = db_file
        self.state_file = state_file
        self.conn = sqlite3.connect(self.db_file, check_same_thread=False)
        self._setup_db()
        self.lock = threading.Lock()

    def _setup_db(self):
        c = self.conn.cursor()
        c.execute('''CREATE TABLE IF NOT EXISTS pages (
            url TEXT PRIMARY KEY,
            title TEXT,
            status_code INTEGER,
            depth INTEGER,
            response_time REAL
        )''')
        self.conn.commit()

    def save_page(self, url, title, status_code, depth, response_time):
        with self.lock:
            c = self.conn.cursor()
            try:
                c.execute('''INSERT OR REPLACE INTO pages (url, title, status_code, depth, response_time)
                             VALUES (?, ?, ?, ?, ?)''',
                          (url, title, status_code, depth, response_time))
                self.conn.commit()
            except Exception as e:
                logger.error(f"DB error: {e}")

    def export_to_csv(self, filename):
        with self.lock:
            c = self.conn.cursor()
            c.execute('SELECT url, title, status_code, depth, response_time FROM pages')
            rows = c.fetchall()
            if not rows:
                return
            with open(filename, 'w', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                writer.writerow(['url', 'title', 'status_code', 'depth', 'response_time'])
                writer.writerows(rows)

    def get_all_pages(self):
        with self.lock:
            c = self.conn.cursor()
            c.execute('SELECT url, title, status_code, depth, response_time FROM pages ORDER BY depth, url')
            return c.fetchall()

    def clear_pages(self):
        with self.lock:
            c = self.conn.cursor()
            c.execute('DELETE FROM pages')
            self.conn.commit()

    def save_state(self, visited, graph, queue, stack, pqueue, stats, duplicate_hashes):
        state = {
            'visited': visited,
            'graph': graph,
            'queue': queue,
            'stack': stack,
            'pqueue': pqueue,
            'stats': stats,
            'duplicate_hashes': duplicate_hashes
        }
        with open(self.state_file, 'w', encoding='utf-8') as f:
            json.dump(state, f)

    def load_state(self):
        if not os.path.exists(self.state_file):
            return None
        with open(self.state_file, 'r', encoding='utf-8') as f:
            return json.load(f)

    def close(self):
        self.conn.close()


# ================= Security Manager =================
class SecurityManager:
    """
    Handles URL validation, robots.txt, rate limiting, HTTPS cert check, input sanitization.
    """
    def __init__(self, user_agent='AdvancedWebCrawlerBot/1.0', rate_limit=1.0):
        self.user_agent = user_agent
        self.rate_limit = rate_limit
        self.last_request_time = 0
        self.robots_cache = {}
        self.lock = threading.Lock()

    def is_valid_url(self, url):
        return is_valid_url(url)

    def sanitize(self, s):
        return sanitize_input(s)

    def get_robots(self, url):
        domain = get_domain(url)
        if domain not in self.robots_cache:
            self.robots_cache[domain] = get_robots_parser(url)
        return self.robots_cache[domain]

    def can_fetch(self, url):
        try:
            rp = self.get_robots(url)
            return rp.can_fetch(self.user_agent, url)
        except Exception:
            return True

    def enforce_rate_limit(self):
        with self.lock:
            now = time.time()
            elapsed = now - self.last_request_time
            if elapsed < self.rate_limit:
                time.sleep(self.rate_limit - elapsed)
            self.last_request_time = time.time()

    def validate_https(self, url):
        return validate_https(url)


# ================= Crawler Engine =================
class CrawlerEngine:
    """
    Main crawling engine supporting BFS, DFS, Priority, multithreading,
    duplicate/broken/keyword detection, PageRank, and stats.
    Designed for thread-safe GUI integration.
    """
    def __init__(self, start_url, depth, algorithm, num_threads, keyword, same_domain, storage, security, gui_callback=None):
        self.start_url = start_url
        self.depth = depth
        self.algorithm = algorithm.upper()
        self.num_threads = num_threads
        self.keyword = keyword
        self.same_domain = same_domain
        self.storage = storage
        self.security = security
        self.gui_callback = gui_callback
        self.graph = Graph()
        self.visited = VisitedURLManager()
        self.duplicate_hashes = set()
        self.stats = {
            'total': 0,
            'broken': 0,
            'duplicates': 0,
            'keyword_hits': 0,
            'start_time': time.time(),
            'pages': []
        }
        self._stop_event = threading.Event()
        self._lock = threading.Lock()
        self._queue = Queue()
        self._stack = Stack()
        self._pqueue = PriorityQueue()
        self._domain = get_domain(start_url)

    def stop(self):
        self._stop_event.set()

    def is_stopped(self):
        return self._stop_event.is_set()

    def _update_gui(self, event, data=None):
        if self.gui_callback:
            self.gui_callback(event, data)

    def _process_page(self, url, depth):
        if self.is_stopped():
            return
        if url in self.visited:
            return
        if not self.security.is_valid_url(url):
            return
        if self.same_domain and get_domain(url) != self._domain:
            return
        if not self.security.can_fetch(url):
            return
        self.security.enforce_rate_limit()
        try:
            headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/116.0 Safari/537.36'}
            resp = None
            for attempt in range(3):
                try:
                    resp = requests.get(url, headers=headers, timeout=10, verify=False)
                    break
                except requests.RequestException as e:
                    self._update_gui('log', f"[ERROR] Request failed (attempt {attempt+1}): {url} ({e})")
                    time.sleep(2)
            if resp is None:
                raise Exception("All retries failed")
        except Exception as e:
            self._update_gui('log', f"[ERROR] Request failed: {url} ({e})")
            with self._lock:
                self.stats['broken'] += 1
            return
        status_code = resp.status_code
        title = ''
        response_time = resp.elapsed.total_seconds() if hasattr(resp, 'elapsed') else None
        html = resp.text if resp.status_code == 200 else ''
        is_broken = resp.status_code >= 400
        is_duplicate = False
        keyword_hit = False
        if html:
            content_hash = hash_content(html)
            with self._lock:
                if content_hash in self.duplicate_hashes:
                    is_duplicate = True
                else:
                    self.duplicate_hashes.add(content_hash)
            soup = BeautifulSoup(html, 'html.parser')
            title_tag = soup.find('title')
            title = title_tag.text.strip() if title_tag else ''
            if self.keyword and self.keyword.lower() in html.lower():
                keyword_hit = True
        with self._lock:
            self.visited.add(url)
            self.stats['total'] += 1
            if is_broken:
                self.stats['broken'] += 1
            if is_duplicate:
                self.stats['duplicates'] += 1
            if keyword_hit:
                self.stats['keyword_hits'] += 1
            self.stats['pages'].append({
                'url': url,
                'title': title,
                'status_code': status_code,
                'depth': depth,
                'response_time': response_time
            })
        self.storage.save_page(url, title, status_code, depth, response_time)
        self._update_gui('progress', self.stats)
        if html:
            links = self._extract_links(html, url)
            return links
        return set()

    def _extract_links(self, html, base_url):
        soup = BeautifulSoup(html, 'html.parser')
        links = set()
        for tag in soup.find_all('a', href=True):
            href = tag['href']
            url = normalize_url(href, base_url)
            if self.security.is_valid_url(url):
                if not self.same_domain or get_domain(url) == self._domain:
                    links.add(url)
        return links

    def crawl(self):
        self._update_gui('log', f"[INFO] Starting crawl: {self.start_url} (Depth: {self.depth}, Algo: {self.algorithm}, Threads: {self.num_threads})")
        self.stats['start_time'] = time.time()
        self._stop_event.clear()
        if self.algorithm == 'BFS':
            self._queue.enqueue((self.start_url, 0))
            self.graph.add_node(self.start_url)
            self._crawl_parallel(self._queue, mode='bfs')
        elif self.algorithm == 'DFS':
            self._stack.push((self.start_url, 0))
            self.graph.add_node(self.start_url)
            self._crawl_parallel(self._stack, mode='dfs')
        elif self.algorithm == 'PRIORITY':
            self._pqueue.push((self.start_url, 0), 0)
            self.graph.add_node(self.start_url)
            self._crawl_parallel(self._pqueue, mode='priority')
        # Performance analysis
        elapsed = time.time() - self.stats['start_time']
        self.stats['elapsed'] = elapsed
        self.stats['pages_per_sec'] = self.stats['total'] / elapsed if elapsed > 0 else 0
        self.stats['memory'] = memory_usage_mb()
        self._update_gui('done', self.stats)

    def _crawl_parallel(self, container, mode):
        with ThreadPoolExecutor(max_workers=self.num_threads) as executor:
            futures = set()
            while (not container.is_empty() or futures) and not self.is_stopped():
                # Submit up to num_threads tasks
                while len(futures) < self.num_threads and not container.is_empty():
                    if mode == 'bfs':
                        item = container.dequeue()
                    elif mode == 'dfs':
                        item = container.pop()
                    elif mode == 'priority':
                        item = container.pop()
                    else:
                        break
                    if not item:
                        continue
                    url, depth = item
                    if depth > self.depth:
                        continue
                    futures.add(executor.submit(self._crawl_worker, url, depth, container, mode))
                if not futures:
                    break
                # Wait for any future to complete
                done, futures = self._wait_any(futures)
        self._update_gui('log', f"[INFO] Crawl finished.")

    def _crawl_worker(self, url, depth, container, mode):
        links = self._process_page(url, depth)
        if links:
            for link in links:
                self.graph.add_edge(url, link)
                if link not in self.visited:
                    if mode == 'bfs':
                        container.enqueue((link, depth + 1))
                    elif mode == 'dfs':
                        container.push((link, depth + 1))
                    elif mode == 'priority':
                        priority = depth + 1
                        if self.keyword and self.keyword.lower() in link.lower():
                            priority -= 1
                        container.push((link, depth + 1), priority)

    def _wait_any(self, futures):
        done = set()
        try:
            for future in as_completed(futures, timeout=1):
                done.add(future)
                break  # Only wait for one to finish
        except TimeoutError:
            pass
        not_done = futures - done
        return done, not_done


# ================= WebCrawler (Standalone CLI) =================
class WebCrawler:
    """Advanced Web Crawler supporting BFS/DFS, multithreading, persistence, and security."""
    def __init__(self, start_url, depth, algorithm, num_threads, keyword=None, resume=False):
        self.start_url = start_url
        self.depth = depth
        self.algorithm = algorithm.upper()
        self.num_threads = num_threads
        self.keyword = keyword
        self.graph = Graph()
        self.visited = VisitedURLManager()
        self.domain = get_domain(start_url)
        self.robots = get_robots_parser(start_url)
        self.lock = threading.Lock()
        self.stats = {
            'total': 0,
            'broken': 0,
            'duplicates': 0,
            'keyword_hits': 0,
            'start_time': time.time(),
            'pages': []
        }
        self.rate_limit = 1
        self.last_request_time = 0
        self.resume = resume
        self.state_file = 'crawler_state.json'
        self.db_file = 'crawler_data.db'
        self.duplicate_hashes = set()
        self._setup_db()
        if resume:
            self._load_state()

    def _setup_db(self):
        conn = sqlite3.connect(self.db_file)
        c = conn.cursor()
        c.execute('''CREATE TABLE IF NOT EXISTS pages (
            url TEXT PRIMARY KEY,
            title TEXT,
            status_code INTEGER,
            depth INTEGER,
            response_time REAL
        )''')
        conn.commit()
        conn.close()

    def _save_to_db(self, url, title, status_code, depth, response_time):
        conn = sqlite3.connect(self.db_file)
        c = conn.cursor()
        try:
            c.execute('''INSERT OR REPLACE INTO pages (url, title, status_code, depth, response_time)
                         VALUES (?, ?, ?, ?, ?)''',
                      (url, title, status_code, depth, response_time))
            conn.commit()
        except Exception:
            pass
        finally:
            conn.close()

    def _save_state(self):
        state = {
            'visited': list(self.visited.visited),
            'graph': {k: list(v) for k, v in self.graph.adj.items()},
            'stats': self.stats,
            'duplicate_hashes': list(self.duplicate_hashes)
        }
        with open(self.state_file, 'w') as f:
            json.dump(state, f)

    def _load_state(self):
        if not os.path.exists(self.state_file):
            return
        with open(self.state_file, 'r') as f:
            state = json.load(f)
        self.visited.visited = set(state.get('visited', []))
        self.graph.adj = {k: set(v) for k, v in state.get('graph', {}).items()}
        self.stats = state.get('stats', self.stats)
        self.duplicate_hashes = set(state.get('duplicate_hashes', []))

    def _can_fetch(self, url):
        try:
            return self.robots.can_fetch('*', url)
        except Exception:
            return True

    def _rate_limit_wait(self):
        now = time.time()
        elapsed = now - self.last_request_time
        if elapsed < self.rate_limit:
            time.sleep(self.rate_limit - elapsed)
        self.last_request_time = time.time()

    def _fetch(self, url):
        self._rate_limit_wait()
        try:
            headers = {'User-Agent': 'AdvancedWebCrawlerBot/1.0'}
            resp = requests.get(url, headers=headers, timeout=5, verify=False)
            return resp
        except Exception:
            return None

    def _extract_links(self, html, base_url):
        soup = BeautifulSoup(html, 'html.parser')
        links = set()
        for tag in soup.find_all('a', href=True):
            href = tag['href']
            url = normalize_url(href, base_url)
            if is_valid_url(url) and get_domain(url) == self.domain:
                links.add(url)
        return links

    def _process_page(self, url, depth):
        if url in self.visited:
            return
        if not self._can_fetch(url):
            return
        resp = self._fetch(url)
        status_code = resp.status_code if resp else None
        title = ''
        response_time = resp.elapsed.total_seconds() if resp else None
        html = resp.text if resp and resp.status_code == 200 else ''
        is_broken = resp is None or resp.status_code >= 400
        is_duplicate = False
        keyword_hit = False
        if html:
            content_hash = hash_content(html)
            with self.lock:
                if content_hash in self.duplicate_hashes:
                    is_duplicate = True
                else:
                    self.duplicate_hashes.add(content_hash)
            soup = BeautifulSoup(html, 'html.parser')
            title_tag = soup.find('title')
            title = title_tag.text.strip() if title_tag else ''
            if self.keyword and self.keyword.lower() in html.lower():
                keyword_hit = True
        with self.lock:
            self.visited.add(url)
            self.stats['total'] += 1
            if is_broken:
                self.stats['broken'] += 1
            if is_duplicate:
                self.stats['duplicates'] += 1
            if keyword_hit:
                self.stats['keyword_hits'] += 1
            self.stats['pages'].append({
                'url': url,
                'title': title,
                'status_code': status_code,
                'depth': depth,
                'response_time': response_time
            })
        self._save_to_db(url, title, status_code, depth, response_time)
        return html, status_code, is_broken, is_duplicate, keyword_hit

    def crawl(self):
        if self.algorithm == 'BFS':
            self._bfs()
        else:
            self._dfs()
        self._save_state()

    def _bfs(self):
        """Breadth-First Search crawl (O(V+E))."""
        q = Queue()
        q.enqueue((self.start_url, 0))
        self.graph.add_node(self.start_url)
        while not q.is_empty():
            url, depth = q.dequeue()
            if depth > self.depth:
                continue
            if url in self.visited:
                continue
            result = self._process_page(url, depth)
            html = result[0] if result else None
            if html:
                links = self._extract_links(html, url)
                for link in links:
                    self.graph.add_edge(url, link)
                    if link not in self.visited:
                        q.enqueue((link, depth + 1))
            self._print_stats()

    def _dfs(self):
        """Depth-First Search crawl (O(V+E))."""
        s = Stack()
        s.push((self.start_url, 0))
        self.graph.add_node(self.start_url)
        while not s.is_empty():
            url, depth = s.pop()
            if depth > self.depth:
                continue
            if url in self.visited:
                continue
            result = self._process_page(url, depth)
            html = result[0] if result else None
            if html:
                links = self._extract_links(html, url)
                for link in links:
                    self.graph.add_edge(url, link)
                    if link not in self.visited:
                        s.push((link, depth + 1))
            self._print_stats()

    def _print_stats(self):
        elapsed = time.time() - self.stats['start_time']
        print(f"\rCrawled: {self.stats['total']} | Broken: {self.stats['broken']} | Duplicates: {self.stats['duplicates']} | Keyword Hits: {self.stats['keyword_hits']} | Time: {elapsed:.1f}s", end='')

    def summary(self):
        print("\n\n===== Crawl Summary =====")
        print(f"Total pages crawled: {self.stats['total']}")
        print(f"Broken links: {self.stats['broken']}")
        print(f"Duplicate pages: {self.stats['duplicates']}")
        print(f"Keyword hits: {self.stats['keyword_hits']}")
        print(f"Elapsed time: {time.time() - self.stats['start_time']:.1f}s")
        print(f"Results saved to {self.db_file} and {self.state_file}")


# ================= Tkinter GUI Application =================
class WebCrawlerGUI(tk.Tk):
    def destroy(self):
        try:
            if hasattr(self, 'crawler') and self.crawler:
                self.crawler.stop()
            # Auto-backup crawl results to a timestamped CSV before clearing
            self._backup_and_clear()
            if hasattr(self, 'storage') and self.storage:
                self.storage.close()
        except Exception as e:
            print(f"[ERROR] During shutdown: {e}")
        super().destroy()

    def _backup_and_clear(self):
        try:
            sm = StorageManager()
            rows = sm.get_all_pages()
            if rows:
                backup_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'backups')
                os.makedirs(backup_dir, exist_ok=True)
                timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                backup_file = os.path.join(backup_dir, f'crawl_backup_{timestamp}.csv')
                with open(backup_file, 'w', newline='', encoding='utf-8') as f:
                    writer = csv.writer(f)
                    writer.writerow(['url', 'title', 'status_code', 'depth', 'response_time'])
                    writer.writerows(rows)
                logger.info(f"Backup saved to {backup_file}")
            sm.clear_pages()
            sm.close()
        except Exception as e:
            logger.error(f"Backup/clear error: {e}")

    def _on_closing(self):
        self.destroy()

    def run(self):
        self.protocol("WM_DELETE_WINDOW", self._on_closing)
        self.mainloop()

    def _add_tooltip(self, widget, text):
        def on_enter(event):
            self.tooltip = tk.Toplevel(widget)
            self.tooltip.wm_overrideredirect(True)
            x = widget.winfo_rootx() + 20
            y = widget.winfo_rooty() + 20
            self.tooltip.wm_geometry(f"+{x}+{y}")
            label = tk.Label(self.tooltip, text=text, background="#ffffe0", relief="solid", borderwidth=1, font=("Arial", 9))
            label.pack()
        def on_leave(event):
            if hasattr(self, 'tooltip'):
                self.tooltip.destroy()
        widget.bind("<Enter>", on_enter)
        widget.bind("<Leave>", on_leave)

    def __init__(self):
        super().__init__()
        self.title("Advanced Web Crawler")
        self.geometry("1000x750")
        self.resizable(False, False)
        self.crawler = None
        self.storage = None
        # Clear old crawl data on startup so results start fresh
        self._clear_old_data()
        self._build_gui()

    def _clear_old_data(self):
        try:
            sm = StorageManager()
            sm.clear_pages()
            sm.close()
        except Exception:
            pass

    def _build_gui(self):
        # Top Frame: Inputs
        input_frame = ttk.LabelFrame(self, text="Crawl Settings", padding=10)
        input_frame.pack(fill="x", padx=10, pady=5)

        ttk.Label(input_frame, text="Start URL:").grid(row=0, column=0, sticky="e")
        self.url_var = tk.StringVar()
        url_entry = ttk.Entry(input_frame, textvariable=self.url_var, width=50)
        url_entry.grid(row=0, column=1, sticky="w", padx=5)
        self._add_tooltip(url_entry, "Enter the starting URL (http/https)")

        ttk.Label(input_frame, text="Depth:").grid(row=0, column=2, sticky="e")
        self.depth_var = tk.IntVar(value=2)
        depth_spin = ttk.Spinbox(input_frame, from_=1, to=10, textvariable=self.depth_var, width=5)
        depth_spin.grid(row=0, column=3, sticky="w", padx=5)
        self._add_tooltip(depth_spin, "Set crawl depth (levels of links to follow)")

        ttk.Label(input_frame, text="Threads:").grid(row=0, column=4, sticky="e")
        self.threads_var = tk.IntVar(value=4)
        threads_spin = ttk.Spinbox(input_frame, from_=1, to=16, textvariable=self.threads_var, width=5)
        threads_spin.grid(row=0, column=5, sticky="w", padx=5)
        self._add_tooltip(threads_spin, "Number of threads for concurrent crawling")

        ttk.Label(input_frame, text="Keyword:").grid(row=1, column=0, sticky="e")
        self.keyword_var = tk.StringVar()
        keyword_entry = ttk.Entry(input_frame, textvariable=self.keyword_var, width=20)
        keyword_entry.grid(row=1, column=1, sticky="w", padx=5)
        self._add_tooltip(keyword_entry, "Keyword to search for in crawled pages (optional)")

        ttk.Label(input_frame, text="Algorithm:").grid(row=1, column=2, sticky="e")
        self.algo_var = tk.StringVar(value="BFS")
        algo_menu = ttk.Combobox(input_frame, textvariable=self.algo_var, values=["BFS", "DFS", "PRIORITY"], state="readonly", width=10)
        algo_menu.grid(row=1, column=3, sticky="w", padx=5)
        self._add_tooltip(algo_menu, "Select crawl algorithm: BFS, DFS, or Priority")

        self.same_domain_var = tk.BooleanVar(value=True)
        same_domain_cb = ttk.Checkbutton(input_frame, text="Restrict to same domain", variable=self.same_domain_var)
        same_domain_cb.grid(row=1, column=4, columnspan=2, sticky="w", padx=5)
        self._add_tooltip(same_domain_cb, "If checked, only crawl links within the same domain")

        # Button Frame
        btn_frame = ttk.Frame(self)
        btn_frame.pack(fill="x", padx=10, pady=5)
        self.start_btn = ttk.Button(btn_frame, text="Start Crawl", command=self._on_start)
        self._add_tooltip(self.start_btn, "Start a new crawl with the above settings")
        self.start_btn.pack(side="left", padx=5)
        self.stop_btn = ttk.Button(btn_frame, text="Stop", command=self._on_stop, state="disabled")
        self._add_tooltip(self.stop_btn, "Stop the current crawl")
        self.stop_btn.pack(side="left", padx=5)
        self.resume_btn = ttk.Button(btn_frame, text="Resume", command=self._on_resume)
        self._add_tooltip(self.resume_btn, "Resume crawl from last saved state")
        self.resume_btn.pack(side="left", padx=5)
        self.results_btn = ttk.Button(btn_frame, text="View Results", command=self._on_view_results)
        self._add_tooltip(self.results_btn, "View crawled pages from the database")
        self.results_btn.pack(side="left", padx=5)
        self.export_btn = ttk.Button(btn_frame, text="Export to CSV", command=self._on_export, state="disabled")
        self._add_tooltip(self.export_btn, "Export crawl results to a CSV file")
        self.export_btn.pack(side="right", padx=5)

        # Progress Bar
        progress_frame = ttk.Frame(self)
        progress_frame.pack(fill="x", padx=10, pady=5)
        self.progress_var = tk.DoubleVar()
        self.progress = ttk.Progressbar(progress_frame, variable=self.progress_var, maximum=100)
        self.progress.pack(fill="x", expand=True)

        # Log Window
        log_frame = ttk.LabelFrame(self, text="Crawl Log", padding=10)
        log_frame.pack(fill="both", expand=True, padx=10, pady=5)
        self.log_text = scrolledtext.ScrolledText(log_frame, height=15, state="disabled", font=("Consolas", 10))
        self.log_text.pack(fill="both", expand=True)

        # Stats Panel
        stats_frame = ttk.LabelFrame(self, text="Statistics", padding=10)
        stats_frame.pack(fill="x", padx=10, pady=5)
        self.stats_vars = {
            'total': tk.StringVar(value="0"),
            'broken': tk.StringVar(value="0"),
            'duplicates': tk.StringVar(value="0"),
            'keyword_hits': tk.StringVar(value="0"),
            'elapsed': tk.StringVar(value="0.0s"),
            'pages_per_sec': tk.StringVar(value="0"),
            'memory': tk.StringVar(value="0 MB"),
        }
        ttk.Label(stats_frame, text="Total Pages:").grid(row=0, column=0, sticky="e")
        ttk.Label(stats_frame, textvariable=self.stats_vars['total']).grid(row=0, column=1, sticky="w")
        ttk.Label(stats_frame, text="Broken Links:").grid(row=0, column=2, sticky="e")
        ttk.Label(stats_frame, textvariable=self.stats_vars['broken']).grid(row=0, column=3, sticky="w")
        ttk.Label(stats_frame, text="Duplicates:").grid(row=0, column=4, sticky="e")
        ttk.Label(stats_frame, textvariable=self.stats_vars['duplicates']).grid(row=0, column=5, sticky="w")
        ttk.Label(stats_frame, text="Keyword Hits:").grid(row=1, column=0, sticky="e")
        ttk.Label(stats_frame, textvariable=self.stats_vars['keyword_hits']).grid(row=1, column=1, sticky="w")
        ttk.Label(stats_frame, text="Elapsed Time:").grid(row=1, column=2, sticky="e")
        ttk.Label(stats_frame, textvariable=self.stats_vars['elapsed']).grid(row=1, column=3, sticky="w")
        ttk.Label(stats_frame, text="Pages/sec:").grid(row=1, column=4, sticky="e")
        ttk.Label(stats_frame, textvariable=self.stats_vars['pages_per_sec']).grid(row=1, column=5, sticky="w")
        ttk.Label(stats_frame, text="Memory:").grid(row=2, column=0, sticky="e")
        ttk.Label(stats_frame, textvariable=self.stats_vars['memory']).grid(row=2, column=1, sticky="w")

    def _on_start(self):
        url = self.url_var.get().strip()
        if not url or not is_valid_url(url):
            messagebox.showerror("Error", "Please enter a valid URL (http:// or https://)")
            return
        self._log("[INFO] Starting crawl...")
        self.start_btn.config(state="disabled")
        self.stop_btn.config(state="normal")
        self.resume_btn.config(state="disabled")
        self.export_btn.config(state="disabled")
        self.progress_var.set(0)
        self._reset_stats()
        self.crawler_thread = threading.Thread(target=self._start_crawl, daemon=True)
        self.crawler_thread.start()

    def _start_crawl(self):
        url = self.url_var.get().strip()
        depth = self.depth_var.get()
        threads = self.threads_var.get()
        keyword = self.keyword_var.get().strip() or None
        algo = self.algo_var.get().strip().upper()
        same_domain = self.same_domain_var.get()
        self.storage = StorageManager()
        self.security = SecurityManager()
        self.crawler = CrawlerEngine(
            url, depth, algo, threads, keyword, same_domain,
            self.storage, self.security, gui_callback=self._threadsafe_gui_update
        )
        try:
            self.crawler.crawl()
        except Exception as e:
            self._threadsafe_gui_update('log', f"[ERROR] {e}")
        finally:
            self._threadsafe_gui_update('done', self.crawler.stats)

    def _on_stop(self):
        self._log("[INFO] Stopping crawl...")
        if hasattr(self, 'crawler') and self.crawler:
            self.crawler.stop()
        self.start_btn.config(state="normal")
        self.stop_btn.config(state="disabled")
        self.resume_btn.config(state="normal")
        self.export_btn.config(state="normal")

    def _on_resume(self):
        self._log("[INFO] Resume crawl pressed.")
        self.start_btn.config(state="disabled")
        self.stop_btn.config(state="normal")
        self.resume_btn.config(state="disabled")
        self.export_btn.config(state="disabled")
        self.progress_var.set(0)
        self._reset_stats()
        self.crawler_thread = threading.Thread(target=self._resume_crawl, daemon=True)
        self.crawler_thread.start()

    def _resume_crawl(self):
        self.storage = StorageManager()
        self.security = SecurityManager()
        state = self.storage.load_state()
        if not state:
            self._threadsafe_gui_update('log', '[ERROR] No saved state found.')
            self._threadsafe_gui_update('done', {})
            return
        url = self.url_var.get().strip() or self._get_url_from_state(state)
        depth = self.depth_var.get() or state['stats'].get('depth', 2)
        threads = self.threads_var.get() or 4
        keyword = self.keyword_var.get().strip() or None
        algo = self.algo_var.get().strip().upper() or 'BFS'
        same_domain = self.same_domain_var.get()
        self.crawler = CrawlerEngine(
            url, depth, algo, threads, keyword, same_domain,
            self.storage, self.security, gui_callback=self._threadsafe_gui_update
        )
        # Restore state
        self.crawler.visited.from_list(state.get('visited', []))
        self.crawler.graph.from_dict(state.get('graph', {}))
        self.crawler.duplicate_hashes = set(state.get('duplicate_hashes', []))
        self.crawler.stats = state.get('stats', self.crawler.stats)
        self.crawler._queue.from_list(state.get('queue', []))
        self.crawler._stack.from_list(state.get('stack', []))
        self.crawler._pqueue.from_list(state.get('pqueue', []))
        try:
            self.crawler.crawl()
        except Exception as e:
            self._threadsafe_gui_update('log', f"[ERROR] {e}")
        finally:
            self._threadsafe_gui_update('done', self.crawler.stats)

    def _get_url_from_state(self, state):
        if 'stats' in state and 'pages' in state['stats'] and state['stats']['pages']:
            return state['stats']['pages'][0]['url']
        return ''

    def _on_view_results(self):
        win = tk.Toplevel(self)
        win.title("Crawl Results")
        win.geometry("950x500")
        win.resizable(True, True)
        # Summary bar
        summary_var = tk.StringVar(value="Total: 0  |  OK (< 400): 0  |  Broken (>= 400): 0")
        ttk.Label(win, textvariable=summary_var, font=("Arial", 11, "bold")).pack(pady=(10, 5))
        # Status label (shows crawling / idle)
        status_var = tk.StringVar(value="")
        status_lbl = ttk.Label(win, textvariable=status_var, foreground="gray")
        status_lbl.pack()
        # Treeview
        cols = ("url", "title", "status", "depth", "time")
        tree_frame = ttk.Frame(win)
        tree_frame.pack(fill="both", expand=True, padx=10, pady=5)
        tree_scroll_y = ttk.Scrollbar(tree_frame, orient="vertical")
        tree_scroll_x = ttk.Scrollbar(tree_frame, orient="horizontal")
        tree = ttk.Treeview(tree_frame, columns=cols, show="headings",
                            yscrollcommand=tree_scroll_y.set, xscrollcommand=tree_scroll_x.set)
        tree_scroll_y.config(command=tree.yview)
        tree_scroll_x.config(command=tree.xview)
        tree.heading("url", text="URL")
        tree.heading("title", text="Title")
        tree.heading("status", text="Status")
        tree.heading("depth", text="Depth")
        tree.heading("time", text="Time (s)")
        tree.column("url", width=350, minwidth=150)
        tree.column("title", width=250, minwidth=100)
        tree.column("status", width=70, anchor="center")
        tree.column("depth", width=60, anchor="center")
        tree.column("time", width=80, anchor="center")
        tree.tag_configure("broken", foreground="red")
        tree.pack(side="left", fill="both", expand=True)
        tree_scroll_y.pack(side="right", fill="y")
        tree_scroll_x.pack(side="bottom", fill="x")
        # Close button
        ttk.Button(win, text="Close", command=win.destroy).pack(pady=10)

        # Track how many rows we have already inserted to avoid clearing/re-inserting
        inserted_count = [0]

        def _refresh_results():
            if not win.winfo_exists():
                return
            try:
                sm = StorageManager()
                rows = sm.get_all_pages()
                sm.close()
            except Exception:
                win.after(1500, _refresh_results)
                return
            # Append only new rows (rows are ordered by depth,url — stable order)
            for i in range(inserted_count[0], len(rows)):
                url, title, status, depth, resp_time = rows[i]
                resp_str = f"{resp_time:.3f}" if resp_time is not None else "N/A"
                tag = "broken" if status and status >= 400 else ""
                tree.insert("", "end", values=(url, title or "", status or "N/A", depth, resp_str), tags=(tag,))
            inserted_count[0] = len(rows)
            # Update summary
            total = len(rows)
            broken = sum(1 for r in rows if r[2] and r[2] >= 400)
            ok = total - broken
            summary_var.set(f"Total: {total}  |  OK (< 400): {ok}  |  Broken (>= 400): {broken}")
            # Show live status
            crawling = hasattr(self, 'crawler') and self.crawler and not self.crawler._stop_event.is_set()
            status_var.set("Live — crawling in progress..." if crawling else ("No pages crawled yet." if total == 0 else ""))
            # Keep refreshing while crawling, stop otherwise
            if crawling:
                win.after(1500, _refresh_results)

        _refresh_results()

    def _on_export(self):
        filename = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV Files", "*.csv")])
        if filename:
            self.storage.export_to_csv(filename)
            self._log(f"[INFO] Exported results to {filename}")

    def _reset_stats(self):
        for v in self.stats_vars.values():
            v.set("0")
        self.stats_vars['elapsed'].set("0.0s")
        self.stats_vars['memory'].set("0 MB")

    def _threadsafe_gui_update(self, event, data=None):
        self.after(0, self._gui_update, event, data)

    def _gui_update(self, event, data=None):
        if event == 'log':
            self._log(data)
        elif event == 'progress':
            stats = data
            self.stats_vars['total'].set(str(stats.get('total', 0)))
            self.stats_vars['broken'].set(str(stats.get('broken', 0)))
            self.stats_vars['duplicates'].set(str(stats.get('duplicates', 0)))
            self.stats_vars['keyword_hits'].set(str(stats.get('keyword_hits', 0)))
            elapsed = time.time() - stats.get('start_time', time.time())
            self.stats_vars['elapsed'].set(f"{elapsed:.1f}s")
            total = stats.get('total', 0)
            self.stats_vars['pages_per_sec'].set(f"{total / elapsed:.2f}" if elapsed > 0 else "0")
            self.stats_vars['memory'].set(f"{memory_usage_mb():.2f} MB")
            self.progress_var.set(min(100, total * 10))
        elif event == 'done':
            self.start_btn.config(state="normal")
            self.stop_btn.config(state="disabled")
            self.resume_btn.config(state="normal")
            self.export_btn.config(state="normal")
            self._log("[INFO] Crawl finished.")

    def _log(self, msg):
        self.log_text.configure(state="normal")
        self.log_text.insert("end", msg + "\n")
        self.log_text.see("end")
        self.log_text.configure(state="disabled")


# ================= Unit Tests =================
class TestDataStructures(unittest.TestCase):
    def test_queue(self):
        q = Queue()
        for i in range(100):
            q.enqueue(i)
        for i in range(100):
            self.assertEqual(q.dequeue(), i)
        self.assertTrue(q.is_empty())

    def test_stack(self):
        s = Stack()
        for i in range(100):
            s.push(i)
        for i in reversed(range(100)):
            self.assertEqual(s.pop(), i)
        self.assertTrue(s.is_empty())

    def test_priority_queue(self):
        pq = PriorityQueue()
        pq.push('a', 2)
        pq.push('b', 1)
        pq.push('c', 3)
        self.assertEqual(pq.pop(), 'b')
        self.assertEqual(pq.pop(), 'a')
        self.assertEqual(pq.pop(), 'c')
        self.assertTrue(pq.is_empty())

    def test_graph_insertion(self):
        g = Graph()
        g.add_node('A')
        g.add_edge('A', 'B')
        self.assertIn('A', g)
        self.assertIn('B', g)
        self.assertIn('B', g.get_neighbors('A'))

    def test_url_validation(self):
        self.assertTrue(is_valid_url('http://example.com'))
        self.assertTrue(is_valid_url('https://example.com/path'))
        self.assertFalse(is_valid_url('ftp://example.com'))
        self.assertFalse(is_valid_url('example.com'))

    def test_duplicate_detection(self):
        v = VisitedURLManager()
        v.add('http://a.com')
        self.assertIn('http://a.com', v)
        self.assertNotIn('http://b.com', v)

    def test_bfs_vs_dfs(self):
        g = Graph()
        g.add_edge('A', 'B')
        g.add_edge('A', 'C')
        g.add_edge('B', 'D')
        g.add_edge('C', 'D')
        # BFS order: A, B, C, D
        q = Queue()
        q.enqueue(('A', 0))
        visited = set()
        order = []
        while not q.is_empty():
            node, _ = q.dequeue()
            if node in visited:
                continue
            visited.add(node)
            order.append(node)
            for n in g.get_neighbors(node):
                if n not in visited:
                    q.enqueue((n, 0))
        self.assertEqual(order, ['A', 'B', 'C', 'D'])
        # DFS order
        s = Stack()
        s.push(('A', 0))
        visited = set()
        order = []
        while not s.is_empty():
            node, _ = s.pop()
            if node in visited:
                continue
            visited.add(node)
            order.append(node)
            for n in g.get_neighbors(node):
                if n not in visited:
                    s.push((n, 0))
        self.assertIn(order[0], ['A'])
        self.assertIn('D', order)


# ================= Main Execution Block =================
if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'test':
        unittest.main(argv=[sys.argv[0]])
    else:
        app = WebCrawlerGUI()
        app.run()
