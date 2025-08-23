import React, { useEffect } from 'react';
import './ImageGallery.scss';
import { getResourceUrl } from '../common/resource';
import { IS_DEV } from '../common/env';

interface ImageGalleryProps {
    group: 'test' | 'base';
    round: number;
}

/**
 * 修改后的方案：
 * 由于其他文件使用的是 /mockResult/metrics_result_test.json，
 * 故图片应放在 /mockResult/images 目录下，而非 /mockResult/result/images 目录中。
 * 因此，去掉图片路径中的 result/
 */
export function ImageGallery({ group, round }: ImageGalleryProps) {
    // 临时仅返回一张图片用于确认加载是否正常
    const getImagePaths = () => {
        // 修改前： const testPath = `result/images/${group}_${round}/setup.png`;
        // 修改后：直接使用 images 文件夹，注意 getResourceUrl 内部会拼接基础路径，比如 /mockResult/
        const testPath = `images/${group}_${round}/setup.png`;
        const url = getResourceUrl(testPath);
        console.log(`Test Image: Original path: ${testPath}`);
        console.log(`Test Image: Processed URL: ${url}`);
        return [url];
    };

    const handleImageError = (e: React.SyntheticEvent<HTMLImageElement>) => {
        console.warn(`Failed to load image: ${e.currentTarget.src}`);
        console.warn(`Current origin: ${window.location.origin}`);
        e.currentTarget.style.display = 'none';
    };

    // 在组件挂载时打印调试信息
    useEffect(() => {
        console.log('ImageGallery mounted');
        console.log(`Group: ${group}, Round: ${round}`);
        console.log(`Current environment: ${IS_DEV ? 'Development' : 'Production'}`);
        const paths = getImagePaths();
        console.log('Test Image paths:', paths);
    }, [group, round]);

    return (
        <div className="image-gallery-container">
            <div className="image-gallery">
                {getImagePaths().map((path, index) => (
                    <img 
                        key={index}
                        src={path}
                        alt={`Screenshot ${index}`}
                        className="gallery-image"
                        onError={handleImageError}
                    />
                ))}
            </div>
        </div>
    );
} 