#!/usr/bin/env python3
"""
Script pour ajouter automatiquement les middlewares de logging
aux services CRL et OCSP.
"""

MIDDLEWARE_CODE = '''
# ============================================================================
# MIDDLEWARE - LOGGING DES REQUÊTES
# ============================================================================

@app.before_request
def before_request():
    """Initialise le contexte de la requête avec correlation ID et timestamp"""
    g.start_time = time.time()
    g.correlation_id = get_correlation_id()
    
    correlation_filter = CorrelationFilter(g.correlation_id)
    logger.addFilter(correlation_filter)
    
    logger.info(
        "Requête entrante",
        extra={
            "method": request.method,
            "endpoint": request.path,
            "remote_addr": request.remote_addr
        }
    )


@app.after_request
def after_request(response):
    """Log la réponse avec durée de traitement"""
    duration_ms = (time.time() - g.start_time) * 1000
    
    logger.info(
        "Requête traitée",
        extra={
            "method": request.method,
            "endpoint": request.path,
            "status_code": response.status_code,
            "duration_ms": round(duration_ms, 2)
        }
    )
    
    logger.filters.clear()
    return response

'''

print("Middleware code ready to add to CRL and OCSP services")
print(MIDDLEWARE_CODE)
