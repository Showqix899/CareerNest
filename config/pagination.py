from rest_framework.pagination import PageNumberPagination

class AddPagination(PageNumberPagination):
    
    """pagination configuration"""
    page_size = 10 #default 10 ites per query 
    page_size_query_param = "page_size" #custom page number
    max_page_size = 50