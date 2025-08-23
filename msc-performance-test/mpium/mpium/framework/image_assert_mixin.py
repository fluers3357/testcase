#!/usr/bin/env python3

import logging
import os.path
import shutil

from ..lib.image import compareImages, searchImage, getImageSize

logger = logging.getLogger("minium")


def found_match_image_file(base_dir: str, base_name, base_size: tuple[int, int]):
    tmp_path = os.path.join(base_dir, "%s@%sx%s.png" % (base_name, base_size[0], base_size[1]))
    if os.path.exists(tmp_path):
        return tmp_path
    return os.path.join(base_dir, "%s.png" % base_name)


class ImageAssertMixin:
    def is_image_assert(self, name):
        return name.startswith("assertImage")

    def compareImageSimilarity(self, base_image_name, target_image_name=None, options=None):
        ASSERT_NAME = "{0}-{1}".format("assertImageSimilarityGreater", len(self.screen_info))
        page_path = self.mini.app.route_return_page.path if self.mini and self.mini.app.route_return_page else ""

        # 计算新图片路径, 如果没有，就截一个
        new_image_path = ""
        if target_image_name is None:
            new_image_path = os.path.join(self.screen_dir, "{0}.png".format(ASSERT_NAME))
            self.native.screen_shot(new_image_path)
            self.add_screen(ASSERT_NAME, new_image_path, page_path)
        else:
            new_image_path = os.path.join(self.screen_dir, target_image_name + ".png")

        tmp_dist = "/tmp"

        # 计算原图片路径
        base_dir = self.CONFIG.get("data_dir", None)
        if base_dir is None:
            base_dir = os.path.join(os.path.abspath(os.getcwd()), "data")
        source_image_path = found_match_image_file(base_dir, base_image_name, getImageSize(new_image_path))
        logger.debug("use image: " + source_image_path)

        if not os.path.exists(source_image_path):
            raise AssertionError("图片不存在: %s" % source_image_path)

        compare_options = {"source": source_image_path, "target": new_image_path, "dist": tmp_dist}

        if options is not None:
            if options["crop"] is not None:
                compare_options["crop"] = options["crop"]
            if options["ignoreAreas"] is not None:
                compare_options["ignoreAreas"] = options["ignoreAreas"]

        result = compareImages(compare_options)

        # 转存结果图片
        result_out_image_path = os.path.join(self.screen_dir, "{0}-{1}".format(ASSERT_NAME, "resultOut.gif"))
        shutil.copy(result.get("images").get("resultOut"), result_out_image_path)
        self.add_screen(ASSERT_NAME, result_out_image_path, page_path)
        return result

    def assertImageSimilarityGreater(self, base_image_name, similarity=1, target_image_name=None, options=None):
        result = self.compareImageSimilarity(base_image_name, target_image_name, options)
        actual_similarity = result.get("similarity", 0)
        if actual_similarity < similarity:
            raise AssertionError("image similarity is too low")
        if hasattr(result, "images"):
            del result["images"]
        return result

    def __assertImageContains(self, assert_name, partial_image_name, source_image_name=None, contains=True):
        ASSERT_NAME = "{0}-{1}".format(assert_name, len(self.screen_info))
        page_path = self.mini.app.route_return_page.path if self.mini and self.mini.app.route_return_page else ""

        if source_image_name is None:
            filename = "{0}.png".format(ASSERT_NAME)
            new_image_path = os.path.join(self.screen_dir, filename)
            self.native.screen_shot(new_image_path)
            self.add_screen(ASSERT_NAME, new_image_path, page_path)
        else:
            new_image_path = os.path.join(self.screen_dir, source_image_name + ".png")

        if not os.path.exists(new_image_path):
            raise AssertionError("图片不存在: %s" % new_image_path)

        tmp_dist = "/tmp"
        base_dir = self.CONFIG.get("data_dir", None)
        if base_dir is None:
            base_dir = os.path.join(os.path.abspath(os.getcwd()), "data")
        target_path = found_match_image_file(base_dir, partial_image_name, getImageSize(new_image_path))
        logger.debug("use image: " + target_path)
        if not os.path.exists(target_path):
            raise AssertionError("图片不存在: %s" % target_path)

        shutil.copy(
            target_path,
            os.path.join(
                self.screen_dir, "{0}-{1}{2}".format(ASSERT_NAME, "target", os.path.splitext(target_path)[-1])
            ),
        )

        compare_options = {"source": new_image_path, "target": target_path, "dist": tmp_dist}

        result = searchImage(compare_options)
        similarity = result.get("similarity", 0)
        found = result.get("match", False) and similarity >= 0.99
        if contains and not found:
            raise AssertionError("cannot find target image")
        if not contains and found:
            raise AssertionError("found target image, but exepect not")
        if found:
            result_out_image_path = os.path.join(self.screen_dir, "{0}-{1}".format(ASSERT_NAME, "resultOut.gif"))
            shutil.copy(result.get("images").get("resultOut"), result_out_image_path)
            self.add_screen(ASSERT_NAME, result_out_image_path, page_path)
        if hasattr(result, "images"):
            del result["images"]
        return result

    def assertImageContains(self, partial_image_name, source_image_name=None):
        return self.__assertImageContains("assertImageContains", partial_image_name, source_image_name, True)

    def assertImageNotContains(self, partial_image_name, source_image_name=None):
        return self.__assertImageContains("assertImageNotContains", partial_image_name, source_image_name, False)
