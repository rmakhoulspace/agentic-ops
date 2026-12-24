while true; do
  curl -s -X POST http://localhost:8000/orders \
    -H "Content-Type: application/json" \
    -d '{"symbol":"AAPL","side":"BUY","quantity":10,"price":250.0}' \
    > /dev/null
  sleep 1
done
