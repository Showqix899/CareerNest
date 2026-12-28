from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from django.core.cache import cache  # Django's cache API: get / set / incr
from rest_framework.pagination import PageNumberPagination
from django.conf import settings
from django.db import transaction
from notifications.models import Notification
from notifications.services import notify
from rest_framework.exceptions import ValidationError
from rest_framework import generics, permissions


from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import (
    OpenApiExample,
    OpenApiParameter,
    OpenApiResponse,
    extend_schema,
)


from .models import SkillEndorsement,User
from .serializers import SkillEndorsementSerializer
from .models import Peer, PeerRequest
from .serializers import PeerRequestSerialzer, SendPeerRequestSerializer, PeerSerializer
from config.cache_set import bump_version,_version_key,_get_version

ID_PARAM = OpenApiParameter("id", OpenApiTypes.UUID, OpenApiParameter.PATH)

CACHE_TTL=settings.CACHE_TTL

class PeerRequestPagination(PageNumberPagination):
    
    """pagination configuration"""
    page_size = 10 #default 10 ites per query 
    page_size_query_param = "page_size" #custom page number
    max_page_size = 50

class PeerPagination(PageNumberPagination):
    
    """pagination configuration"""
    page_size = 10 #default 10 ites per query 
    page_size_query_param = "page_size" #custom page number
    max_page_size = 50



class SendPeerRequestView(APIView):
    """Sending peer request"""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["Peer"],
        summary="Sending peer request to another user",
        request=SendPeerRequestSerializer,
        responses={
            200: OpenApiResponse(description="Peer request has been sent"),
            400: OpenApiResponse(description="Validation error"),
        },
        examples=[
            OpenApiExample(
                "valid uuid of the user",
                value={"receiver": "3fa85f64-5717-4562-b3fc-2c963f66afa6"},
                request_only=True,
            ),
        ],
    )
    def post(self, request):
        serializer = SendPeerRequestSerializer(
            data=request.data, context={"request": request}
        )
        
        """check if the serializer is valid or not and invalidate cache"""

        if serializer.is_valid():
            with transaction.atomic():
                peer_request = serializer.save()
                notify(
                    recipient=peer_request.receiver,
                    actor=request.user,
                    type=Notification.Type.PEER_REQUEST_SENT,
                    message=f"{request.user.full_name} sent you a peer request",
                    data={"peer_request_id": str(peer_request.id)},
                )
                bump_version(peer_request.receiver_id, "peer_request")
                return Response({"message": "peer request has been sent"}, status=status.HTTP_200_OK)


class RjectPeerRequest(APIView):
    """Rejecting peer request"""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["Peer"],
        summary="Rejecting peer request of another user",
        parameters=[ID_PARAM],
        request=None,
        responses={
            200: OpenApiResponse(description="Rejected peer request"),
            404: OpenApiResponse(description="Peer request not found"),
        },
    )
    def post(self, request, id):
        peer_request = get_object_or_404(PeerRequest, id=id, receiver=request.user)

        peer_request.status = PeerRequest.STATUS.reject
        peer_request.save()
        bump_version(peer_request.receiver.id,"peer_request") #invalidate cache
        return Response({"message": "rejected peer request"}, status=status.HTTP_200_OK)


class AcceptingPeerRequest(APIView):
    """Accepting peer request"""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["Peer"],
        summary="Accept peer request of another user",
        parameters=[ID_PARAM],
        request=None,
        responses={
            200: OpenApiResponse(description="You are now peered"),
            404: OpenApiResponse(description="There is no request to accept"),
        },
    )
    def post(self, request, id):
        with transaction.atomic():
            peer_request = get_object_or_404(
                PeerRequest.objects.select_for_update(),
                id=id, receiver=request.user, status=PeerRequest.STATUS.pending,
            )
            Peer.objects.create(sender=peer_request.sender, receiver=peer_request.receiver)
            peer_request.status = PeerRequest.STATUS.accepted
            peer_request.save()
            notify(
                recipient=peer_request.sender,   # the one who asked
                actor=request.user,
                type=Notification.Type.PEER_REQUEST_ACCEPTED,
                message=f"{request.user.full_name} accepted your peer request",
                data={"peer_request_id": str(peer_request.id)},
            )
        bump_version(peer_request.receiver_id, "peer_request")
        bump_version(peer_request.receiver_id, "peer")
        bump_version(peer_request.sender_id, "peer")
        return Response({"message": "you are now peered"}, status=status.HTTP_200_OK)


class ListPeerRequestView(APIView):
    """List of peer requests"""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["Peer"],  # groups the endpoint in Swagger
        summary="All peer requests sent to you",  # one-line description in Swagger
        parameters=[  # documents the query params so Swagger shows input boxes
            OpenApiParameter("page", OpenApiTypes.INT, description="Page number"),
            OpenApiParameter("page_size", OpenApiTypes.INT, description="Items per page (max 50)"),
        ],
        responses={200: PeerRequestSerialzer(many=True)},  # shape of each item in "results"
    )
    def get(self, request):
        user_id = request.user.id  #get the user id 
        version = _get_version(user_id,"peer_request") #current version 
        page = request.query_params.get("page",1) #get the page number
        page_size = request.query_params.get("page_size","default") #get page size of assign default
        
        
        ## Unique per user + version + tag + page + size so each combinaton cachse 
        cache_key = f"peer_request:{user_id}:v{version}:p{page}:s{page_size}"
        
        ## get the cached data 
        cached = cache.get(cache_key)
        
        if cached is not None:
            return Response(cached,status=status.HTTP_200_OK)
        
        #cahce miss 
        # peer_requests = PeerRequest.objects.filter(receiver=request.user,status=PeerRequest.STATUS.pending).order_by("-created_at")
        peer_requests = PeerRequest.objects.filter(status=PeerRequest.STATUS.pending).select_related("sender").order_by("-created_at")
        
        #create paginator
        paginator = PeerRequestPagination()
        
        #pagnate all the peer request (10,10,10,.......)
        page_items = paginator.paginate_queryset(peer_requests,request,view=self)
        
        serializer = PeerRequestSerialzer(page_items,many=True)#serialize the data
        data = paginator.get_paginated_response(serializer.data).data #wraps in {"count "next" "pervious" "results"}
        
        cache.set(cache_key,data,CACHE_TTL) #set cache with key
        return Response(data,status=status.HTTP_200_OK)
        
        
        
class PeerListView(APIView):
    
    permission_classes = [IsAuthenticated]
    
    @extend_schema(
        tags=["Peer"],  # groups the endpoint in Swagger
        summary="All of the peers",  # one-line description in Swagger
        parameters=[  # documents the query params so Swagger shows input boxes
            OpenApiParameter("page", OpenApiTypes.INT, description="Page number"),
            OpenApiParameter("page_size", OpenApiTypes.INT, description="Items per page (max 50)"),
        ],
        responses={200: PeerRequestSerialzer(many=True)},  # shape of each item in "results"
    )
    def get(self,request):
        
        user_id = request.user.id #get user id 
        version = _get_version(user_id,"peer") #current version 
        page = request.query_params.get("page",1) #get the page number 
        page_size = request.query_params.get("page_size","default") #get the page size if provided 
        
        
        #unique cache key 
        cache_key = f"peer:{user_id}:v{version}:p{page}:{page_size}"
        
        ## get the cached data 
        cached = cache.get(cache_key)
        
        if cached is not None:
            #if not cached
            return Response(cached,status=status.HTTP_200_OK)
        
        peer = Peer.objects.filter().select_related("sender","receiver").order_by("-responded_at")
        
        #create pagination 
        paginator = PeerPagination()
        
        #paginate all the peers 
        page_items = paginator.paginate_queryset(peer,request,view=self)
        
        #serialized data 
        serializer = PeerSerializer(page_items,many=True)
        
        data = paginator.get_paginated_response(serializer.data).data
        cache.set(cache_key,data,CACHE_TTL)
        return Response(data,status=status.HTTP_200_OK)




class PeerCancelation(APIView):
    
    """peer canclation login (unfollow/unfriend)"""
    
    permission_classes=[IsAuthenticated]
    @extend_schema(
            tags=["Peer"],  # groups the endpoint in Swagger
            summary="peer cacelation",  # one-line description in Swagger
            parameters=[  # documents the query params so Swagger shows input boxes
                OpenApiParameter("ID", OpenApiTypes.INT, description="Peer ID"),
            ],
            responses={
                        200: OpenApiResponse(description="Peer cacneled"),
                        404: OpenApiResponse(description="Peer request not found / Peer not found"),
        }, 
    )
    def delete(self,request,id):
        
        user = request.user
        
        #get the peer 
        peer = Peer.objects.filter(id=id).select_related("sender","receiver")
        
        if not peer:
            return Response({
                "message":"peer not found"
            },status=status.HTTP_404_NOT_FOUND)
        
        if not peer.sender == user or peer.receiver == user:
            
            return Response({
                "message":"you are not authorized to perfom it. how did you get accese"
            })
            
            
        
        #get the peer request to set status rejected
        peer_request = PeerRequest.objects.get(sender=peer.sender,receiver=peer.receiver)
        if not peer:
            return Response({
                "message":"peer request not found"
            },status=status.HTTP_404_NOT_FOUND)
            
        
        #db queries 
        peer_request.status=PeerRequest.STATUS.reject
        peer.delete()
        peer_request.save()
        
        return Response({
            "message":"peer canceled",
            
        },status = status.HTTP_200_OK)
        
        
        

# 1. Create endorsement
class CreateEndorsementView(generics.CreateAPIView):

    queryset = SkillEndorsement.objects.all()

    serializer_class = SkillEndorsementSerializer

    permission_classes = [permissions.IsAuthenticated]


# 2. Get endorsements received by a user
class UserEndorsementListView(generics.ListAPIView):

    serializer_class = SkillEndorsementSerializer

    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):

        user_id = self.kwargs.get("user_id")

        recipient = get_object_or_404(
            User,
            id=user_id
        )

        return SkillEndorsement.objects.filter(
            recipient=recipient
        ).select_related(
            "endorser",
            "recipient",
            "skill"
        )


# 3. Remove your own endorsement
class DeleteEndorsementView(generics.DestroyAPIView):

    serializer_class = SkillEndorsementSerializer

    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):

        return SkillEndorsement.objects.filter(
            endorser=self.request.user
        )
        
        
class UserSkillEndorsementView(APIView):

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, user_id):

        recipient = get_object_or_404(
            User,
            id=user_id
        )

        profile = recipient.profiles

        skills = profile.Skills.annotate(
            endorsement_count=Count(
                "endorsements",
                filter=Q(
                    endorsements__recipient=recipient
                ),
                distinct=True
            )
        )

        data = []

        for skill in skills:

            endorsed_by_me = SkillEndorsement.objects.filter(
                endorser=request.user,
                recipient=recipient,
                skill=skill
            ).exists()

            data.append({
                "skill_id": str(skill.pk),
                "skill_name": skill.name,
                "endorsement_count": skill.endorsement_count,
                "endorsed_by_me": endorsed_by_me
            })

        return Response({
            "user": recipient.full_name,
            "skills": data
        })