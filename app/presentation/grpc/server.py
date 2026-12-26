from concurrent import futures

import grpc

from contracts.grpc import product_pb2_grpc
from app.presentation.grpc.product_servicer import ProductServicer


def serve():
    server = grpc.server(
        futures.ThreadPoolExecutor(max_workers=10)
    )

    product_pb2_grpc.add_ProductServiceServicer_to_server(
        ProductServicer(),
        server
    )

    server.add_insecure_port("127.0.0.1:50051")

    server.start()
    print("gRPC server started on port 50051.")

    try:
        server.wait_for_termination()
    except KeyboardInterrupt:
        server.stop(grace=5).wait()


if __name__ == "__main__":
    serve()