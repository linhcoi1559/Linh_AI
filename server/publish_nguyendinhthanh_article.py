#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
NguyenDinhThanh.com Website Publisher Client
He thong dang bai tu dong len website ca nhan cua chuyen gia Nguyen Dinh Thanh
Nen tang: Colombo CMS (VHV Media / Site ID: 1002481)
"""

import sys
import os
import re
import json
import argparse
import unicodedata
from typing import Dict, Any, Optional, List
import httpx

SITE_ID = "1002481"
BASE_URL = "https://nguyendinhthanh.com"
DEFAULT_USERNAME = os.getenv("NGUYENDINHTHANH_ADMIN_USER", "thanh.nguyendinh@gmail.com")
DEFAULT_PASSWORD = os.getenv("NGUYENDINHTHANH_ADMIN_PASS", "Admin@!1234")

# Danh muc bai viet chuan
CATEGORIES = {
    "truyen-thong": {"id": "5217975", "title": "Truyền thông"},
    "cai-minh-viet": {"id": "5217962", "title": "Cái mình viết"},
    "van-hoa": {"id": "5217963", "title": "Văn hóa"},
    "sang-tac": {"id": "5217964", "title": "Sáng tác"},
    "cafe-sang": {"id": "5217992", "title": "Cafe sáng"},
    "review": {"id": "5217993", "title": "Review"},
    "dich": {"id": "5217994", "title": "Dịch"},
    "show-dien": {"id": "5217988", "title": "Show diễn"},
    "du-lich": {"id": "5217989", "title": "Du lịch"},
    "am-thuc": {"id": "5217990", "title": "Ẩm thực"},
    "trien-lam": {"id": "5217991", "title": "Triển lãm"}
}

def remove_accents(input_str: str) -> str:
    """Chuyen tieng Viet co dau thanh khong dau"""
    if not input_str:
        return ""
    nfkd_form = unicodedata.normalize('NFKD', input_str)
    return ''.join([c for c in nfkd_form if not unicodedata.combining(c)]).replace('đ', 'd').replace('Đ', 'D')

def slugify(text: str) -> str:
    """Tao slug tieng Viet chuan SEO"""
    text = remove_accents(text).lower()
    text = re.sub(r'[^a-z0-9\s-]', '', text)
    text = re.sub(r'[\s-]+', '-', text).strip('-')
    return text

class NguyenDinhThanhPublisher:
    def __init__(self, username: str = DEFAULT_USERNAME, password: str = DEFAULT_PASSWORD):
        self.username = username
        self.password = password
        self.client = httpx.Client(follow_redirects=True, timeout=30)
        self.security_token = ""
        self.user_id = None
        self.is_logged_in = False

    def login(self) -> bool:
        """Dang nhap vao he thong Colombo / VHV"""
        try:
            r_get = self.client.get(f"{BASE_URL}/page/login")
            m = re.search(r"securityToken:\s*'([a-f0-9]+)'", r_get.text)
            if not m:
                m = re.search(r'name="securityToken"\s+value="([a-f0-9]+)"', r_get.text)
            if not m:
                raise RuntimeError("Khong tim thay securityToken tren trang login")
            self.security_token = m.group(1)

            login_data = {
                "fields[username]": self.username,
                "fields[password]": self.password,
                "site": SITE_ID,
                "securityToken": self.security_token,
                "remember": "1"
            }
            headers = {
                "X-Requested-With": "XMLHttpRequest",
                "Referer": f"{BASE_URL}/page/login",
                "Origin": BASE_URL,
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            }
            r_login = self.client.post(f"{BASE_URL}/api/Member/User/login", data=login_data, headers=headers)
            res = r_login.json()
            if res.get("status") == "SUCCESS":
                self.user_id = res.get("userId", 6301)
                self.is_logged_in = True
                return True
            else:
                raise RuntimeError(f"Dang nhap that bai: {res.get('message')}")
        except Exception as e:
            self.is_logged_in = False
            raise RuntimeError(f"Loi ket noi dang nhap: {str(e)}")

    def ensure_login(self):
        if not self.is_logged_in:
            self.login()

    def upload_image(self, file_path: str) -> Optional[str]:
        """Upload anh dai dien qua /qqupload.php"""
        self.ensure_login()
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"Khong tim thay file anh tai: {file_path}")

        file_name = os.path.basename(file_path)
        with open(file_path, "rb") as fp:
            file_bytes = fp.read()

        # Xac dinh mime-type
        ext = os.path.splitext(file_name)[1].lower()
        mime = "image/jpeg"
        if ext == ".png":
            mime = "image/png"
        elif ext == ".gif":
            mime = "image/gif"
        elif ext == ".webp":
            mime = "image/webp"

        files = {"qqfile": (file_name, file_bytes, mime)}
        params = {"site": SITE_ID, "securityToken": self.security_token}
        data = {"securityToken": self.security_token}
        headers = {
            "X-Requested-With": "XMLHttpRequest",
            "Referer": f"{BASE_URL}/page/CMS/Article/list"
        }

        r_up = self.client.post(f"{BASE_URL}/qqupload.php", params=params, data=data, files=files, headers=headers)
        try:
            res = r_up.json()
            if res.get("success") and res.get("path"):
                return res["path"].replace("\\", "/")
            else:
                raise RuntimeError(f"Upload anh that bai: {r_up.text}")
        except Exception as e:
            raise RuntimeError(f"Loi phan hoi upload anh: {str(e)}")

    def resolve_category_id(self, category_input: str) -> str:
        """Chuyen doi ten hoac slug danh muc thanh category_id"""
        if not category_input:
            return CATEGORIES["truyen-thong"]["id"] # Mac dinh Truyền thông
        
        # Neu da la so ID
        if category_input.isdigit():
            return category_input

        key = slugify(category_input)
        if key in CATEGORIES:
            return CATEGORIES[key]["id"]

        for k, v in CATEGORIES.items():
            if key in k or remove_accents(v["title"]).lower() in key:
                return v["id"]

        return CATEGORIES["truyen-thong"]["id"]

    def publish_article(self,
                        title: str,
                        content: str,
                        brief: str = "",
                        category: str = "truyen-thong",
                        image_path: Optional[str] = None,
                        image_url: Optional[str] = None,
                        slug: str = "",
                        tags: str = "",
                        is_display: bool = True,
                        is_featured: bool = False,
                        is_hot: bool = False,
                        seo_title: str = "",
                        seo_keywords: str = "",
                        seo_description: str = "") -> Dict[str, Any]:
        """Dang bai viet len nguyendinhthanh.com"""
        self.ensure_login()

        # 1. Xu ly Anh dai dien neu co
        image_field_value = ""
        if image_path:
            image_field_value = self.upload_image(image_path)
        elif image_url:
            image_field_value = image_url

        # 2. Xu ly Danh muc
        cat_id = self.resolve_category_id(category)

        # 3. Xu ly Tóm tắt (chapo)
        if not brief:
            clean_text = re.sub(r'<[^>]+>', ' ', content)
            sentences = [s.strip() for s in clean_text.split('.') if s.strip()]
            brief = ('. '.join(sentences[:2]) + '.') if sentences else title
            if len(brief) > 300:
                brief = brief[:297] + '...'

        # 4. Xu ly Noi dung HTML
        if '<p>' not in content and '<br>' not in content and '<div>' not in content:
            paragraphs = [p.strip() for p in content.split('\n\n') if p.strip()]
            formatted_content = "".join([f"<p>{p.replace(chr(10), '<br/>')}</p>" for p in paragraphs])
        else:
            formatted_content = content

        # 5. Xu ly Slug / rewriteURL
        if not slug:
            slug = slugify(title)
        clean_slug = slugify(slug)

        # 6. SEO Meta
        if not seo_title:
            seo_title = title[:70]
        if not seo_keywords:
            seo_keywords = tags if tags else "nguyen dinh thanh, truyen thong, pr, marketing"
        if not seo_description:
            seo_description = brief[:160]

        # 7. Dong goi Post Data
        article_data = {
            "site": SITE_ID,
            "securityToken": self.security_token,
            "type": "Article.News",
            "fields[title]": title,
            "fields[categories]": cat_id,
            "fields[brief]": brief,
            "fields[content]": formatted_content,
            "fields[image]": image_field_value,
            "fields[isDisplay]": "1" if is_display else "0",
            "fields[isFeatured]": "1" if is_featured else "0",
            "fields[isHot]": "1" if is_hot else "0",
            "fields[tag]": tags,
            "fields[rewriteURL]": clean_slug,
            "fields[seoTitle]": seo_title,
            "fields[seoKeywords]": seo_keywords,
            "fields[seoDescription]": seo_description,
            "submitFormId": "1004",
            "moduleId": "1004"
        }

        headers = {
            "X-Requested-With": "XMLHttpRequest",
            "Referer": f"{BASE_URL}/page/CMS/Article/list",
            "Origin": BASE_URL,
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        }

        r_edit = self.client.post(f"{BASE_URL}/api/CMS/Article/edit?site={SITE_ID}", data=article_data, headers=headers)
        try:
            res = r_edit.json()
            if res.get("status") == "SUCCESS":
                article_id = res.get("id")
                # Xac dinh ten danh muc
                cat_name = "Tin tức"
                for k, v in CATEGORIES.items():
                    if v["id"] == cat_id:
                        cat_name = v["title"]
                        break
                
                article_url = f"{BASE_URL}/{clean_slug}.html"
                return {
                    "success": True,
                    "id": article_id,
                    "title": title,
                    "category": cat_name,
                    "category_id": cat_id,
                    "is_display": is_display,
                    "image": image_field_value,
                    "url": article_url,
                    "message": res.get("message", "Đăng bài thành công")
                }
            else:
                return {
                    "success": False,
                    "error": res.get("message", "Lỗi không xác định khi lưu bài"),
                    "raw": res
                }
        except Exception as e:
            return {
                "success": False,
                "error": f"Lỗi parse JSON phản hồi: {str(e)}",
                "raw_text": r_edit.text[:500]
            }

    def delete_article(self, article_id: str) -> Dict[str, Any]:
        """Xoa bai viet theo ID"""
        self.ensure_login()
        headers = {
            "X-Requested-With": "XMLHttpRequest",
            "Referer": f"{BASE_URL}/page/CMS/Article/list"
        }
        r_del = self.client.post(f"{BASE_URL}/api/CMS/Article/delete", data={
            "id": article_id,
            "site": SITE_ID,
            "securityToken": self.security_token
        }, headers=headers)
        return r_del.json()

    def list_articles(self, limit: int = 5, page: int = 1) -> Dict[str, Any]:
        """Lay danh sach bai viet gan nhat"""
        self.ensure_login()
        headers = {
            "X-Requested-With": "XMLHttpRequest",
            "Referer": f"{BASE_URL}/page/CMS/Article/list"
        }
        data = {
            "site": SITE_ID,
            "securityToken": self.security_token,
            "type": "Article.News",
            "itemsPerPage": str(limit),
            "pageNo": str(page)
        }
        r_list = self.client.post(f"{BASE_URL}/api/CMS/Article/selectAll", data=data, headers=headers)
        return r_list.json()

def main():
    parser = argparse.ArgumentParser(description="Đăng bài tự động lên nguyendinhthanh.com")
    parser.add_argument("--title", type=str, help="Tiêu đề bài viết")
    parser.add_argument("--content", type=str, help="Nội dung bài viết (HTML hoặc văn bản)")
    parser.add_argument("--content-file", type=str, help="Đường dẫn file chứa nội dung")
    parser.add_argument("--brief", type=str, default="", help="Tóm tắt ngắn (chapo)")
    parser.add_argument("--category", type=str, default="truyen-thong", help="Tên hoặc ID chuyên mục")
    parser.add_argument("--image", type=str, help="Đường dẫn file ảnh đại diện cần tải lên")
    parser.add_argument("--tags", type=str, default="", help="Từ khóa tag phân cách bởi dấu phẩy")
    parser.add_argument("--slug", type=str, default="", help="Đường dẫn đẹp (slug)")
    parser.add_argument("--draft", action="store_true", help="Lưu ở chế độ ẩn/nháp (isDisplay=0)")
    parser.add_argument("--list", action="store_true", help="Xem danh sách bài viết gần nhất")
    parser.add_argument("--delete", type=str, help="Xóa bài viết theo ID")
    parser.add_argument("--json", action="store_true", help="Xuất kết quả dạng JSON")

    args = parser.parse_args()
    publisher = NguyenDinhThanhPublisher()

    if args.list:
        publisher.login()
        res = publisher.list_articles(limit=5)
        if args.json:
            print(json.dumps(res, ensure_ascii=False, indent=2))
        else:
            items = res.get("items", [])
            print(f"Tổng số bài viết: {res.get('totalItems', 0)}")
            print("-" * 60)
            for it in items:
                print(f"[{it.get('id')}] {it.get('title')} ({it.get('categoryTitle')})")
                print(f"  Ngày: {it.get('day')} | Lượt xem: {it.get('totalViews')} | URL: {BASE_URL}/{it.get('rewriteURL')}")
        return

    if args.delete:
        publisher.login()
        res = publisher.delete_article(args.delete)
        if args.json:
            print(json.dumps(res, ensure_ascii=False, indent=2))
        else:
            print(f"Kết quả xóa: {res.get('message', res)}")
        return

    if not args.title:
        print("Lỗi: Cần cung cấp --title để đăng bài. Dùng --help để xem hướng dẫn.")
        sys.exit(1)

    content_text = args.content or ""
    if args.content_file:
        if os.path.exists(args.content_file):
            with open(args.content_file, "r", encoding="utf-8") as f:
                content_text = f.read()
        else:
            print(f"Lỗi: Không tìm thấy file {args.content_file}")
            sys.exit(1)

    if not content_text:
        print("Lỗi: Cần cung cấp --content hoặc --content-file để đăng bài.")
        sys.exit(1)

    res = publisher.publish_article(
        title=args.title,
        content=content_text,
        brief=args.brief,
        category=args.category,
        image_path=args.image,
        slug=args.slug,
        tags=args.tags,
        is_display=not args.draft
    )

    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        if res.get("success"):
            print("ĐĂNG BÀI THÀNH CÔNG!")
            print(f"- ID: {res['id']}")
            print(f"- Tiêu đề: {res['title']}")
            print(f"- Chuyên mục: {res['category']}")
            print(f"- Trạng thái: {'Công khai' if res['is_display'] else 'Nháp / Ẩn'}")
            print(f"- Link xem bài: {res['url']}")
        else:
            print(f"ĐĂNG BÀI THẤT BẠI: {res.get('error')}")

if __name__ == "__main__":
    main()
