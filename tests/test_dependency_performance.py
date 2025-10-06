"""
Comprehensive test suite for FastAPI dependency performance optimization.

Tests cover:
- Cache functionality and correctness
- Performance improvements and benchmarks
- Memory management and leak prevention
- Thread safety for concurrent requests
- Integration with existing FastAPI dependency system
"""

import asyncio
import pytest
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Dict, Any

from fastapi import FastAPI, Depends, Request
from fastapi.testclient import TestClient
from fastapi.dependencies.performance_cache import (
    cacheable_dependency, 
    get_performance_cache, 
    get_performance_stats,
    reset_performance_stats
)

# Test application setup
app = FastAPI()

# Track dependency calls for testing
call_tracker = {"expensive_calls": 0, "db_calls": 0, "auth_calls": 0}


@cacheable_dependency(expensive=True)
def expensive_dependency():
    """Simulates expensive operation like ML model loading"""
    call_tracker["expensive_calls"] += 1
    time.sleep(0.02)  # Simulate expensive computation
    return {
        "model_id": "ml_model_v2", 
        "loaded_at": time.time(),
        "call_number": call_tracker["expensive_calls"]
    }


@cacheable_dependency
def get_database_connection():
    """Simulates database connection dependency"""
    call_tracker["db_calls"] += 1
    time.sleep(0.01)  # Simulate connection setup
    return {
        "connection_id": f"db_conn_{call_tracker['db_calls']}", 
        "status": "connected"
    }


def get_user_authentication(request: Request):
    """Regular dependency without caching"""
    call_tracker["auth_calls"] += 1
    return {"user_id": "test_user", "authenticated": True}


# Test endpoints
@app.get("/test-expensive")
def test_expensive_endpoint(
    model=Depends(expensive_dependency),
    db=Depends(get_database_connection)
):
    return {"model": model, "database": db}


@app.get("/test-multiple-same")
def test_multiple_same_deps(
    model1=Depends(expensive_dependency),
    model2=Depends(expensive_dependency),
    db1=Depends(get_database_connection),
    db2=Depends(get_database_connection)
):
    return {
        "model1": model1, "model2": model2,
        "db1": db1, "db2": db2
    }


@app.get("/test-mixed")
def test_mixed_dependencies(
    model=Depends(expensive_dependency),
    db=Depends(get_database_connection),
    auth=Depends(get_user_authentication)
):
    return {"model": model, "database": db, "auth": auth}


class TestDependencyPerformanceCache:
    """Test suite for dependency performance caching system"""
    
    def setup_method(self):
        """Reset state before each test"""
        call_tracker["expensive_calls"] = 0
        call_tracker["db_calls"] = 0  
        call_tracker["auth_calls"] = 0
        reset_performance_stats()
    
    def test_basic_caching_functionality(self):
        """Test that cacheable dependencies are properly cached within request"""
        client = TestClient(app)
        
        # First request
        response = client.get("/test-expensive")
        assert response.status_code == 200
        
        # Should call each dependency once
        assert call_tracker["expensive_calls"] == 1
        assert call_tracker["db_calls"] == 1
        
        result = response.json()
        assert "model" in result
        assert "database" in result
        assert result["model"]["call_number"] == 1
    
    def test_multiple_identical_dependencies_cached(self):
        """Test that identical dependencies are cached within same request"""
        client = TestClient(app)
        
        response = client.get("/test-multiple-same")
        assert response.status_code == 200
        
        # Should only call each expensive dependency once despite multiple usage
        assert call_tracker["expensive_calls"] == 1  # Not 2
        assert call_tracker["db_calls"] == 1  # Not 2
        
        result = response.json()
        
        # All instances should have same cached values
        assert result["model1"] == result["model2"]
        assert result["db1"] == result["db2"]
        assert result["model1"]["call_number"] == 1
    
    def test_non_cacheable_dependencies_not_cached(self):
        """Test that non-cacheable dependencies are called each time"""
        client = TestClient(app)
        
        # Make multiple requests
        response1 = client.get("/test-mixed")
        response2 = client.get("/test-mixed")
        
        # Cacheable dependencies should be optimized per request
        # but auth (non-cacheable) should be called each time
        assert call_tracker["auth_calls"] == 2  # Called for each request
        
        # Each request should work correctly
        assert response1.status_code == 200
        assert response2.status_code == 200
    
    def test_performance_improvement_measurement(self):
        """Test measurable performance improvements"""
        client = TestClient(app)
        
        # Measure time for endpoint with multiple identical dependencies
        start_time = time.time()
        response = client.get("/test-multiple-same")
        end_time = time.time()
        
        duration = end_time - start_time
        
        assert response.status_code == 200
        
        # Should be significantly faster than 4 * 0.02s (without caching)
        assert duration < 0.06, f"Too slow: {duration:.3f}s - caching not working"
        
        # Should only call expensive dependency once
        assert call_tracker["expensive_calls"] == 1
        assert call_tracker["db_calls"] == 1
    
    def test_cache_isolation_between_requests(self):
        """Test that cache is properly isolated between requests"""
        client = TestClient(app)
        
        # First request
        response1 = client.get("/test-expensive")
        first_model_id = response1.json()["model"]["call_number"]
        
        # Second request should get fresh dependencies (new request scope)
        response2 = client.get("/test-expensive")
        second_model_id = response2.json()["model"]["call_number"]
        
        # Should have called dependency twice (once per request)
        assert call_tracker["expensive_calls"] == 2
        assert first_model_id == 1
        assert second_model_id == 2
    
    def test_performance_analytics(self):
        """Test performance monitoring and analytics"""
        client = TestClient(app)
        
        # Make some requests to generate data
        client.get("/test-expensive")
        client.get("/test-multiple-same")
        client.get("/test-mixed")
        
        stats = get_performance_stats()
        
        # Verify analytics structure
        assert "total_requests" in stats
        assert "cache_hits" in stats
        assert "cache_misses" in stats  
        assert "cache_hit_rate" in stats
        assert "average_request_time" in stats
        
        # Should have some cache activity
        assert stats["total_dependency_calls"] > 0
        assert stats["cached_dependencies"] > 0
    
    def test_concurrent_request_safety(self):
        """Test thread safety with concurrent requests"""
        client = TestClient(app)
        
        def make_request():
            return client.get("/test-multiple-same")
        
        # Make 10 concurrent requests
        with ThreadPoolExecutor(max_workers=10) as executor:
            futures = [executor.submit(make_request) for _ in range(10)]
            responses = [future.result() for future in futures]
        
        # All requests should succeed
        for response in responses:
            assert response.status_code == 200
        
        # Should have called dependencies (some calls expected due to concurrency)
        # but fewer than 20 total calls (10 requests * 2 deps each without caching)
        total_calls = call_tracker["expensive_calls"] + call_tracker["db_calls"]  
        assert total_calls < 20, f"Too many calls: {total_calls} - concurrency issue"
    
    def test_memory_leak_prevention(self):
        """Test that cache doesn't cause memory leaks"""
        client = TestClient(app)
        cache = get_performance_cache()
        
        # Make many requests
        for i in range(100):
            client.get("/test-expensive")
            
            # Cache should be cleared after each request
            # (we can't directly test this but can verify the system remains stable)
        
        # System should remain stable with reasonable call counts
        assert call_tracker["expensive_calls"] == 100  # One per request
        
        # Analytics should show the requests
        stats = get_performance_stats()
        assert stats["total_requests"] == 100
    
    def test_error_handling_and_fallback(self):
        """Test that caching errors don't break the application"""
        
        @cacheable_dependency  
        def problematic_dependency():
            """Dependency that might cause caching issues"""
            call_tracker["expensive_calls"] += 1
            # Return non-serializable object to test error handling
            return {"data": lambda x: x}  # Functions aren't easily cacheable
        
        @app.get("/test-error-handling")
        def test_error_endpoint(dep=Depends(problematic_dependency)):
            return {"result": "success"}
        
        client = TestClient(app)
        
        # Should still work even if caching has issues
        response = client.get("/test-error-handling")
        assert response.status_code == 200
        assert response.json()["result"] == "success"


class TestPerformanceBenchmarks:
    """Performance benchmark tests with measurable improvements"""
    
    def test_dependency_call_reduction(self):
        """Benchmark showing reduction in dependency calls"""
        client = TestClient(app)
        reset_performance_stats()
        
        # Make request with multiple identical dependencies
        client.get("/test-multiple-same")
        
        # Should call each dependency type only once despite multiple uses
        assert call_tracker["expensive_calls"] == 1
        assert call_tracker["db_calls"] == 1
        
        stats = get_performance_stats()
        assert stats["cache_hits"] > 0, "No cache hits recorded"
    
    def test_response_time_improvement(self):
        """Benchmark showing response time improvements"""
        client = TestClient(app)
        
        # Measure endpoint with caching
        times = []
        for _ in range(10):
            start = time.time()
            response = client.get("/test-multiple-same")
            end = time.time()
            times.append(end - start)
            assert response.status_code == 200
        
        avg_time = sum(times) / len(times)
        
        # Should be faster than 4 * 0.02s (multiple expensive deps without caching)
        expected_uncached_time = 4 * 0.02  # 0.08s
        improvement_threshold = expected_uncached_time * 0.6  # At least 40% improvement
        
        assert avg_time < improvement_threshold, (
            f"Average time {avg_time:.3f}s not fast enough. "
            f"Expected < {improvement_threshold:.3f}s"
        )
    
    def test_throughput_improvement(self):
        """Test that caching improves overall throughput"""
        client = TestClient(app)
        
        # Measure throughput over short period
        start_time = time.time()
        request_count = 0
        
        # Make requests for 1 second
        while time.time() - start_time < 1.0:
            response = client.get("/test-multiple-same")
            assert response.status_code == 200
            request_count += 1
        
        duration = time.time() - start_time
        throughput = request_count / duration
        
        # Should achieve reasonable throughput (baseline expectation)
        assert throughput > 10, f"Low throughput: {throughput:.1f} req/sec"
        
        print(f"Achieved throughput: {throughput:.1f} requests/second")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])