#!/usr/bin/env bash
# Local Connector - Detect and connect to locally running services

source "$AIDEV_HOME/dev-tools/core/lib/utils/logger.sh"

# Detect if a service is running locally
detect_local_service() {
    local service="$1"
    local port="${2:-}"
    
    case "$service" in
        postgresql)
            detect_local_postgresql "$port"
            ;;
        redis)
            detect_local_redis "$port"
            ;;
        qdrant)
            detect_local_qdrant "$port"
            ;;
        mongodb)
            detect_local_mongodb "$port"
            ;;
        elasticsearch)
            detect_local_elasticsearch "$port"
            ;;
        minio)
            detect_local_minio "$port"
            ;;
        ollama)
            detect_local_ollama "$port"
            ;;
        grafana)
            detect_local_grafana "$port"
            ;;
        prometheus)
            detect_local_prometheus "$port"
            ;;
        *)
            log_warn "Unknown service for detection: $service"
            return 1
            ;;
    esac
}

# PostgreSQL detection
detect_local_postgresql() {
    local port="${1:-5432}"
    
    # Check port
    if ! nc -z localhost "$port" 2>/dev/null; then
        return 1
    fi
    
    # Try to connect with common defaults
    local test_cmd="psql -h localhost -p $port -U postgres -d postgres -c 'SELECT 1' 2>/dev/null"
    if eval "$test_cmd" >/dev/null 2>&1; then
        log_debug "PostgreSQL detected on port $port (user: postgres)"
        return 0
    fi
    
    # Try with ai_dev user
    test_cmd="psql -h localhost -p $port -U ai_dev -d ai_dev -c 'SELECT 1' 2>/dev/null"
    if eval "$test_cmd" >/dev/null 2>&1; then
        log_debug "PostgreSQL detected on port $port (user: ai_dev)"
        return 0
    fi
    
    return 1
}

# Redis detection
detect_local_redis() {
    local port="${1:-6379}"
    
    if ! nc -z localhost "$port" 2>/dev/null; then
        return 1
    fi
    
    if redis-cli -h localhost -p "$port" ping 2>/dev/null | grep -q "PONG"; then
        log_debug "Redis detected on port $port"
        return 0
    fi
    
    return 1
}

# Qdrant detection
detect_local_qdrant() {
    local port="${1:-6333}"
    
    if ! nc -z localhost "$port" 2>/dev/null; then
        return 1
    fi
    
    if curl -s "http://localhost:$port/health" 2>/dev/null | grep -q "ok"; then
        log_debug "Qdrant detected on port $port"
        return 0
    fi
    
    return 1
}

# MongoDB detection
detect_local_mongodb() {
    local port="${1:-27017}"
    
    if ! nc -z localhost "$port" 2>/dev/null; then
        return 1
    fi
    
    if mongosh --host localhost --port "$port" --eval "db.runCommand({ping: 1})" --quiet 2>/dev/null | grep -q "ok"; then
        log_debug "MongoDB detected on port $port"
        return 0
    fi
    
    return 1
}

# Elasticsearch detection
detect_local_elasticsearch() {
    local port="${1:-9200}"
    
    if ! nc -z localhost "$port" 2>/dev/null; then
        return 1
    fi
    
    if curl -s "http://localhost:$port/_cluster/health" 2>/dev/null | grep -q "status"; then
        log_debug "Elasticsearch detected on port $port"
        return 0
    fi
    
    return 1
}

# MinIO detection
detect_local_minio() {
    local port="${1:-9000}"
    
    if ! nc -z localhost "$port" 2>/dev/null; then
        return 1
    fi
    
    if curl -s "http://localhost:$port/minio/health/live" 2>/dev/null | grep -q "OK"; then
        log_debug "MinIO detected on port $port"
        return 0
    fi
    
    return 1
}

# Ollama detection
detect_local_ollama() {
    local port="${1:-11434}"
    
    if ! nc -z localhost "$port" 2>/dev/null; then
        return 1
    fi
    
    if curl -s "http://localhost:$port/api/tags" 2>/dev/null | grep -q "models"; then
        log_debug "Ollama detected on port $port"
        return 0
    fi
    
    return 1
}

# Grafana detection
detect_local_grafana() {
    local port="${1:-3000}"
    
    if ! nc -z localhost "$port" 2>/dev/null; then
        return 1
    fi
    
    if curl -s "http://localhost:$port/api/health" 2>/dev/null | grep -q "ok"; then
        log_debug "Grafana detected on port $port"
        return 0
    fi
    
    return 1
}

# Prometheus detection
detect_local_prometheus() {
    local port="${1:-9090}"
    
    if ! nc -z localhost "$port" 2>/dev/null; then
        return 1
    fi
    
    if curl -s "http://localhost:$port/-/healthy" 2>/dev/null | grep -q "Prometheus Server is Healthy"; then
        log_debug "Prometheus detected on port $port"
        return 0
    fi
    
    return 1
}

# Detect all available local services
detect_all_local_services() {
    local services=("postgresql" "redis" "qdrant" "mongodb" "elasticsearch" "minio" "ollama" "grafana" "prometheus")
    local detected=()
    
    for service in "${services[@]}"; do
        if detect_local_service "$service"; then
            detected+=("$service")
        fi
    done
    
    printf '%s\n' "${detected[@]}"
}

# Get local service connection info
get_local_service_info() {
    local service="$1"
    
    case "$service" in
        postgresql)
            get_postgresql_info
            ;;
        redis)
            get_redis_info
            ;;
        qdrant)
            get_qdrant_info
            ;;
        mongodb)
            get_mongodb_info
            ;;
        *)
            echo "{}"
            ;;
    esac
}

get_postgresql_info() {
    local port=5432
    local host="localhost"
    local user="postgres"
    local password=""
    local db="postgres"
    
    # Try to detect actual config
    if [[ -f ~/.pgpass ]]; then
        # Parse .pgpass for local entries
        while IFS=':' read -r h p db u pwd; do
            if [[ "$h" == "localhost" || "$h" == "127.0.0.1" ]]; then
                host="$h"
                port="$p"
                db="$db"
                user="$u"
                password="$pwd"
                break
            fi
        done < ~/.pgpass
    fi
    
    jq -n \
        --arg host "$host" \
        --arg port "$port" \
        --arg user "$user" \
        --arg password "$password" \
        --arg db "$db" \
        '{host: $host, port: $port, user: $user, password: $password, db: $db}'
}

get_redis_info() {
    local port=6379
    local host="localhost"
    local password=""
    
    if [[ -n "${REDIS_PASSWORD:-}" ]]; then
        password="$REDIS_PASSWORD"
    fi
    
    jq -n \
        --arg host "$host" \
        --arg port "$port" \
        --arg password "$password" \
        '{host: $host, port: $port, password: $password}'
}

get_qdrant_info() {
    local port=6333
    local host="localhost"
    local api_key=""
    
    if [[ -n "${QDRANT_API_KEY:-}" ]]; then
        api_key="$QDRANT_API_KEY"
    fi
    
    jq -n \
        --arg host "$host" \
        --arg port "$port" \
        --arg api_key "$api_key" \
        '{host: $host, port: $port, api_key: $api_key}'
}

get_mongodb_info() {
    local port=27017
    local host="localhost"
    local user=""
    local password=""
    local db="admin"
    
    if [[ -n "${MONGODB_URI:-}" ]]; then
        local uri="$MONGODB_URI"
        if [[ "$uri" =~ mongodb://([^:]+):([^@]+)@([^:]+):([0-9]+)/(.+) ]]; then
            user="${BASH_REMATCH[1]}"
            password="${BASH_REMATCH[2]}"
            host="${BASH_REMATCH[3]}"
            port="${BASH_REMATCH[4]}"
            db="${BASH_REMATCH[5]}"
        elif [[ "$uri" =~ mongodb://([^:]+):([0-9]+)/(.+) ]]; then
            host="${BASH_REMATCH[1]}"
            port="${BASH_REMATCH[2]}"
            db="${BASH_REMATCH[3]}"
        fi
    fi
    
    jq -n \
        --arg host "$host" \
        --arg port "$port" \
        --arg user "$user" \
        --arg password "$password" \
        --arg db "$db" \
        '{host: $host, port: $port, user: $user, password: $password, db: $db}'
}