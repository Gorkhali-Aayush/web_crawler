import unittest
import os
from web_crawler import Queue, Stack, PriorityQueue, Graph, is_valid_url, VisitedURLManager, StorageManager

class TestQueue(unittest.TestCase):
    def test_enqueue_dequeue(self):
        q = Queue()
        for i in range(10):
            q.enqueue(i)
        for i in range(10):
            self.assertEqual(q.dequeue(), i)
        self.assertTrue(q.is_empty())

    def test_empty_dequeue(self):
        q = Queue()
        self.assertIsNone(q.dequeue())

    def test_len_and_to_list(self):
        q = Queue()
        items = [1, 2, 3]
        for item in items:
            q.enqueue(item)
        self.assertEqual(len(q), 3)
        self.assertEqual(q.to_list(), items)

    def test_from_list(self):
        q = Queue()
        q.from_list([4, 5, 6])
        self.assertEqual(q.to_list(), [4, 5, 6])

class TestStack(unittest.TestCase):
    def test_push_pop(self):
        s = Stack()
        for i in range(10):
            s.push(i)
        for i in reversed(range(10)):
            self.assertEqual(s.pop(), i)
        self.assertTrue(s.is_empty())

    def test_empty_pop(self):
        s = Stack()
        self.assertIsNone(s.pop())

    def test_len_and_to_list(self):
        s = Stack()
        items = [1, 2, 3]
        for item in items:
            s.push(item)
        self.assertEqual(len(s), 3)
        self.assertEqual(s.to_list(), list(reversed(items)))

    def test_from_list(self):
        s = Stack()
        s.from_list([4, 5, 6])
        self.assertEqual(s.to_list(), [6, 5, 4])

class TestPriorityQueue(unittest.TestCase):
    def test_priority(self):
        pq = PriorityQueue()
        pq.push('a', 2)
        pq.push('b', 1)
        pq.push('c', 3)
        self.assertEqual(pq.pop(), 'b')
        self.assertEqual(pq.pop(), 'a')
        self.assertEqual(pq.pop(), 'c')
        self.assertTrue(pq.is_empty())

    def test_empty_pop(self):
        pq = PriorityQueue()
        self.assertIsNone(pq.pop())

    def test_len_and_to_list(self):
        pq = PriorityQueue()
        pq.push('x', 5)
        pq.push('y', 2)
        self.assertEqual(len(pq), 2)
        self.assertIn(('y', 2), [(item[1], item[0]) for item in pq.to_list()])

    def test_from_list(self):
        pq = PriorityQueue()
        pq.from_list([(1, 'a'), (2, 'b')])
        self.assertEqual(len(pq), 2)

class TestGraph(unittest.TestCase):
    def test_graph_insertion(self):
        g = Graph()
        g.add_node('A')
        g.add_edge('A', 'B')
        self.assertIn('A', g)
        self.assertIn('B', g)
        self.assertIn('B', g.get_neighbors('A'))

    def test_edges_and_nodes(self):
        g = Graph()
        g.add_edge('A', 'B')
        g.add_edge('B', 'C')
        self.assertEqual(set(g.nodes()), {'A', 'B', 'C'})
        self.assertIn(('A', 'B'), g.edges())
        self.assertIn(('B', 'C'), g.edges())

    def test_in_degree(self):
        g = Graph()
        g.add_edge('A', 'B')
        g.add_edge('C', 'B')
        indeg = g.in_degree()
        self.assertEqual(indeg['B'], 2)

    def test_top_n_linked(self):
        g = Graph()
        g.add_edge('A', 'B')
        g.add_edge('C', 'B')
        g.add_edge('B', 'D')
        top = g.top_n_linked(1)
        self.assertEqual(top[0][0], 'B')

class TestURLValidation(unittest.TestCase):
    def test_valid_url(self):
        self.assertTrue(is_valid_url('http://example.com'))
        self.assertTrue(is_valid_url('https://example.com/path'))
        self.assertFalse(is_valid_url('ftp://example.com'))
        self.assertFalse(is_valid_url('example.com'))

    def test_edge_cases(self):
        self.assertFalse(is_valid_url(''))
        self.assertFalse(is_valid_url('http:/bad'))

class TestVisitedURLManager(unittest.TestCase):
    def test_duplicate_detection(self):
        v = VisitedURLManager()
        v.add('http://a.com')
        self.assertIn('http://a.com', v)
        self.assertNotIn('http://b.com', v)

    def test_len_and_to_list(self):
        v = VisitedURLManager()
        v.add('http://a.com')
        v.add('http://b.com')
        self.assertEqual(len(v), 2)
        self.assertTrue(isinstance(v.to_list(), list))

    def test_from_list(self):
        v = VisitedURLManager()
        items = ['hash1', 'hash2']
        v.from_list(items)
        self.assertEqual(set(v.to_list()), set(items))

class TestStorageManagerResults(unittest.TestCase):
    DB_FILE = 'test_view_results.db'

    def setUp(self):
        if os.path.exists(self.DB_FILE):
            os.remove(self.DB_FILE)
        self.sm = StorageManager(db_file=self.DB_FILE)

    def tearDown(self):
        self.sm.close()
        if os.path.exists(self.DB_FILE):
            os.remove(self.DB_FILE)

    def test_get_all_pages_empty(self):
        rows = self.sm.get_all_pages()
        self.assertEqual(rows, [])

    def test_get_all_pages_returns_stored_pages(self):
        self.sm.save_page('https://example.com', 'Example', 200, 0, 0.123)
        self.sm.save_page('https://example.com/about', 'About', 200, 1, 0.456)
        rows = self.sm.get_all_pages()
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0][0], 'https://example.com')

    def test_get_all_pages_column_order(self):
        self.sm.save_page('https://example.com', 'Title', 200, 0, 0.5)
        row = self.sm.get_all_pages()[0]
        self.assertEqual(row[0], 'https://example.com')
        self.assertEqual(row[1], 'Title')
        self.assertEqual(row[2], 200)
        self.assertEqual(row[3], 0)
        self.assertAlmostEqual(row[4], 0.5, places=2)

    def test_get_all_pages_ordered_by_depth(self):
        self.sm.save_page('https://deep.com', 'Deep', 200, 3, 0.1)
        self.sm.save_page('https://shallow.com', 'Shallow', 200, 0, 0.2)
        self.sm.save_page('https://mid.com', 'Mid', 200, 1, 0.3)
        rows = self.sm.get_all_pages()
        depths = [r[3] for r in rows]
        self.assertEqual(depths, sorted(depths))

    def test_broken_link_counting(self):
        self.sm.save_page('https://ok.com', 'OK', 200, 0, 0.1)
        self.sm.save_page('https://notfound.com', 'NF', 404, 0, 0.2)
        self.sm.save_page('https://error.com', 'Err', 500, 0, 0.3)
        rows = self.sm.get_all_pages()
        broken = sum(1 for r in rows if r[2] and r[2] >= 400)
        ok = sum(1 for r in rows if r[2] and r[2] < 400)
        self.assertEqual(broken, 2)
        self.assertEqual(ok, 1)

if __name__ == '__main__':
    unittest.main(verbosity=2)
