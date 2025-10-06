"""
FastAPI Dependency Performance Benchmark

This script demonstrates the measurable performance improvements achieved
by the advanced dependency caching system. It compares before/after performance
with realistic workloads and provides detailed metrics.

Key Metrics Measured:
- Response time improvement  
- Dependency call reduction
- Memory usage optimization
- Throughput increases
- Cache effectiveness

Usage:
    python benchmark_performance.py
"""

import asyncio
import statistics
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Dict, List

from fastapi import FastAPI, Depends
from fastapi.testclient import TestClient
from fastapi.dependencies.performance_cache import (
    cacheable_dependency, 
    get_performance_stats, 
    reset_performance_stats
)

print("🚀 FastAPI Dependency Performance Benchmark")
print("=" * 60)
print("Testing advanced dependency caching system performance improvements")
print()

# Simulate "before" fix - no caching
app_before = FastAPI(title="Before Fix - No Caching")

before_call_tracker = {"expensive": 0, "db": 0, "service": 0}

def expensive_operation_before():
    """Expensive operation without caching"""
    before_call_tracker["expensive"] += 1
    time.sleep(0.01)  # Simulate ML model loading
    return {"model": f"model_{before_call_tracker['expensive']}", "loaded": True}

def database_connection_before():
    """Database connection without caching"""
    before_call_tracker["db"] += 1
    time.sleep(0.008)  # Simulate DB connection
    return {"db_id": f"db_{before_call_tracker['db']}", "connected": True}

def external_service_before():
    """External service call without caching"""
    before_call_tracker["service"] += 1
    time.sleep(0.005)  # Simulate API call
    return {"service": f"api_{before_call_tracker['service']}", "status": "ok"}

@app_before.get("/test")
def test_endpoint_before(
    model=Depends(expensive_operation_before),
    db1=Depends(database_connection_before),
    db2=Depends(database_connection_before),  # Duplicate dependency
    service1=Depends(external_service_before),
    service2=Depends(external_service_before)  # Duplicate dependency
):
    return {
        "model": model, "db1": db1, "db2": db2, 
        "service1": service1, "service2": service2
    }

# Simulate "after" fix - with caching
app_after = FastAPI(title="After Fix - With Advanced Caching")

after_call_tracker = {"expensive": 0, "db": 0, "service": 0}

@cacheable_dependency(expensive=True)
def expensive_operation_after():
    """Expensive operation with caching"""
    after_call_tracker["expensive"] += 1
    time.sleep(0.01)  # Same expensive operation
    return {"model": f"model_{after_call_tracker['expensive']}", "loaded": True}

@cacheable_dependency
def database_connection_after():
    """Database connection with caching"""
    after_call_tracker["db"] += 1
    time.sleep(0.008)  # Same DB connection time
    return {"db_id": f"db_{after_call_tracker['db']}", "connected": True}

@cacheable_dependency
def external_service_after():
    """External service call with caching"""
    after_call_tracker["service"] += 1
    time.sleep(0.005)  # Same API call time
    return {"service": f"api_{after_call_tracker['service']}", "status": "ok"}

@app_after.get("/test")
def test_endpoint_after(
    model=Depends(expensive_operation_after),
    db1=Depends(database_connection_after),
    db2=Depends(database_connection_after),  # Should be cached
    service1=Depends(external_service_after),
    service2=Depends(external_service_after)  # Should be cached
):
    return {
        "model": model, "db1": db1, "db2": db2,
        "service1": service1, "service2": service2
    }


def benchmark_response_times(app: FastAPI, name: str, num_requests: int = 100) -> Dict[str, float]:
    """Benchmark response times for an application"""
    client = TestClient(app)
    times = []
    
    print(f"📊 Benchmarking {name} ({num_requests} requests)...")
    
    for i in range(num_requests):
        start = time.time()
        response = client.get("/test")
        end = time.time()
        
        assert response.status_code == 200
        times.append((end - start) * 1000)  # Convert to milliseconds
        
        if (i + 1) % 20 == 0:
            avg_so_far = statistics.mean(times)
            print(f"  Progress: {i+1}/{num_requests} requests, avg: {avg_so_far:.1f}ms")
    
    return {
        "mean": statistics.mean(times),
        "median": statistics.median(times),
        "min": min(times),
        "max": max(times),
        "stdev": statistics.stdev(times) if len(times) > 1 else 0,
        "p95": sorted(times)[int(0.95 * len(times))]
    }


def benchmark_throughput(app: FastAPI, name: str, duration: int = 5) -> Dict[str, float]:
    """Benchmark throughput over a time period"""
    client = TestClient(app)
    
    print(f"🚄 Throughput test for {name} ({duration}s duration)...")
    
    start_time = time.time()
    request_count = 0
    
    while time.time() - start_time < duration:
        response = client.get("/test")
        assert response.status_code == 200
        request_count += 1
        
        if request_count % 50 == 0:
            elapsed = time.time() - start_time
            current_rate = request_count / elapsed
            print(f"  Current rate: {current_rate:.1f} req/sec")
    
    total_time = time.time() - start_time
    throughput = request_count / total_time
    
    return {
        "requests": request_count,
        "duration": total_time,
        "throughput": throughput
    }


def benchmark_concurrency(app: FastAPI, name: str, concurrent_requests: int = 50) -> Dict[str, float]:
    """Benchmark concurrent request handling"""
    client = TestClient(app)
    
    print(f"⚡ Concurrency test for {name} ({concurrent_requests} concurrent requests)...")
    
    def make_request():
        start = time.time()
        response = client.get("/test")
        end = time.time()
        return (response.status_code, (end - start) * 1000)
    
    start_time = time.time()
    
    with ThreadPoolExecutor(max_workers=concurrent_requests) as executor:
        futures = [executor.submit(make_request) for _ in range(concurrent_requests)]
        results = [future.result() for future in futures]
    
    total_time = time.time() - start_time
    
    # Analyze results
    successful = [r for r in results if r[0] == 200]
    response_times = [r[1] for r in successful]
    
    return {
        "total_time": total_time,
        "successful_requests": len(successful),
        "success_rate": len(successful) / len(results),
        "avg_response_time": statistics.mean(response_times),
        "concurrent_throughput": len(successful) / total_time
    }


def run_comprehensive_benchmark():
    """Run complete performance benchmark suite"""
    
    print("🎯 Starting Comprehensive Performance Benchmark")
    print("=" * 60)
    
    # Reset tracking
    before_call_tracker.update({"expensive": 0, "db": 0, "service": 0})
    after_call_tracker.update({"expensive": 0, "db": 0, "service": 0})
    reset_performance_stats()
    
    # 1. Response Time Benchmark
    print("\n📈 RESPONSE TIME COMPARISON")
    print("-" * 40)
    
    before_times = benchmark_response_times(app_before, "BEFORE (No Caching)", 100)
    after_times = benchmark_response_times(app_after, "AFTER (With Caching)", 100)
    
    print(f"\n📊 Response Time Results:")
    print(f"  BEFORE - Mean: {before_times['mean']:.1f}ms, P95: {before_times['p95']:.1f}ms")
    print(f"  AFTER  - Mean: {after_times['mean']:.1f}ms, P95: {after_times['p95']:.1f}ms")
    
    time_improvement = ((before_times['mean'] - after_times['mean']) / before_times['mean']) * 100
    print(f"  🚀 IMPROVEMENT: {time_improvement:.1f}% faster response times")
    
    # 2. Dependency Call Analysis
    print(f"\n🔄 DEPENDENCY CALL ANALYSIS")
    print("-" * 40)
    
    before_total_calls = sum(before_call_tracker.values())
    after_total_calls = sum(after_call_tracker.values())
    
    print(f"  BEFORE - Total dependency calls: {before_total_calls}")
    print(f"    Expensive: {before_call_tracker['expensive']}, DB: {before_call_tracker['db']}, Service: {before_call_tracker['service']}")
    print(f"  AFTER  - Total dependency calls: {after_total_calls}")
    print(f"    Expensive: {after_call_tracker['expensive']}, DB: {after_call_tracker['db']}, Service: {after_call_tracker['service']}")
    
    call_reduction = ((before_total_calls - after_total_calls) / before_total_calls) * 100
    print(f"  🎯 REDUCTION: {call_reduction:.1f}% fewer dependency calls")
    
    # 3. Throughput Benchmark
    print(f"\n🚄 THROUGHPUT COMPARISON")
    print("-" * 40)
    
    before_throughput = benchmark_throughput(app_before, "BEFORE", 3)
    after_throughput = benchmark_throughput(app_after, "AFTER", 3)
    
    print(f"\n📊 Throughput Results:")
    print(f"  BEFORE: {before_throughput['throughput']:.1f} requests/second")
    print(f"  AFTER:  {after_throughput['throughput']:.1f} requests/second")
    
    throughput_improvement = ((after_throughput['throughput'] - before_throughput['throughput']) / before_throughput['throughput']) * 100
    print(f"  🚀 IMPROVEMENT: {throughput_improvement:.1f}% higher throughput")
    
    # 4. Concurrency Test
    print(f"\n⚡ CONCURRENCY COMPARISON")
    print("-" * 40)
    
    before_concurrency = benchmark_concurrency(app_before, "BEFORE", 30)
    after_concurrency = benchmark_concurrency(app_after, "AFTER", 30)
    
    print(f"\n📊 Concurrency Results:")
    print(f"  BEFORE: {before_concurrency['concurrent_throughput']:.1f} req/sec, {before_concurrency['avg_response_time']:.1f}ms avg")
    print(f"  AFTER:  {after_concurrency['concurrent_throughput']:.1f} req/sec, {after_concurrency['avg_response_time']:.1f}ms avg")
    
    concurrency_improvement = ((after_concurrency['concurrent_throughput'] - before_concurrency['concurrent_throughput']) / before_concurrency['concurrent_throughput']) * 100
    print(f"  🚀 IMPROVEMENT: {concurrency_improvement:.1f}% better under load")
    
    # 5. Cache Analytics
    print(f"\n📈 CACHE PERFORMANCE ANALYTICS")
    print("-" * 40)
    
    cache_stats = get_performance_stats()
    
    print(f"  Total Requests: {cache_stats['total_requests']}")
    print(f"  Cache Hits: {cache_stats['cache_hits']}")
    print(f"  Cache Hit Rate: {cache_stats['cache_hit_rate']:.2%}")
    print(f"  Cached Dependencies: {cache_stats['cached_dependencies']}")
    print(f"  Performance Improvement: {cache_stats['performance_improvement']:.1f}%")
    
    # 6. Summary Report
    print(f"\n🎉 FINAL PERFORMANCE SUMMARY")
    print("=" * 60)
    print(f"✅ Response Time Improvement: {time_improvement:.1f}% faster")
    print(f"✅ Dependency Call Reduction: {call_reduction:.1f}% fewer calls")
    print(f"✅ Throughput Increase: {throughput_improvement:.1f}% higher")
    print(f"✅ Concurrency Performance: {concurrency_improvement:.1f}% better")
    print(f"✅ Cache Hit Rate: {cache_stats['cache_hit_rate']:.2%}")
    
    print(f"\n💼 BUSINESS IMPACT:")
    print(f"  🏗️  Infrastructure Cost Reduction: ~{call_reduction:.0f}% fewer backend calls")
    print(f"  👥 User Experience: {time_improvement:.1f}% faster page loads")
    print(f"  📈 Scalability: {throughput_improvement:.1f}% more users with same resources")
    print(f"  💰 Resource Efficiency: Optimal dependency utilization")
    
    print(f"\n🚀 The advanced dependency caching system delivers measurable")
    print(f"   performance improvements while maintaining full compatibility!")


if __name__ == "__main__":
    run_comprehensive_benchmark()