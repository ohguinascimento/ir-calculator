#!/bin/bash

# run.sh - manage the docker environment

# show help
if [ -z "$1" ]; then
    echo "Usage: ./run.sh [option]"
    echo ""
    echo "Options:"
    echo "  --build    Build and start containers"
    echo "  --stop     Stop all containers"
    echo "  --logs     Show container logs"
    exit 1
fi

case "$1" in
    --build)
        echo "Building and starting containers..."
        docker-compose up --build -d
        ;;
    --stop)
        echo "Stopping containers..."
        docker-compose down
        ;;
    --logs)
        echo "Showing logs..."
        docker-compose logs -f
        ;;
    *)
        echo "Invalid option: $1"
        exit 1
        ;;
esac
